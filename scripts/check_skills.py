#!/usr/bin/env python3
"""Check that the skills under skills/ match the comet_ml source in this repo.

Run from the repository root so `import comet_ml` loads the synced comet_ml/
directory (its dependencies come from an installed comet-ml of the same
version: `pip install comet-ml==<version>`).

Checks:
  1. Every skills/<name>/SKILL.md has front matter with `name: <name>` and a
     description of at most 1024 characters.
  2. Relative Markdown links resolve to files.
  3. Python code blocks parse.
  4. `import comet_ml...` / `from comet_ml... import x` and dotted
     `comet_ml.a.b` references resolve.
  5. Links to files in this GitHub repo point at files that exist; with
     --check-urls, every other http(s) link returns 200 (docs links).
  6. Method calls on the usual receivers (`api.x(`, `experiment.x(`, ...)
     and bare `name(` calls in inline code name something that exists in the
     SDK classes, or is a known comet-mcp tool.
  7. When comet-mcp is installed (`pip install "comet-mcp>=1.5,<2"`): MCP_TOOLS
     is exactly the set of tools it registers, and the argument names shown in
     `tool(arg, ...)` inline code are arguments of that tool.

Exit status 1 lists every problem; 0 means the skills are consistent.
"""

import ast
import builtins
import importlib
import pathlib
import re
import sys
import urllib.request

REPO_BLOB = "https://github.com/comet-ml/comet-python-sdk/blob/main/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
sys.path.insert(0, str(ROOT))

# Tools of the comet-mcp server (github.com/comet-ml/comet-mcp, comet_mcp/tools.py).
MCP_TOOLS = {
    "list_experiments", "get_default_workspace", "get_experiment_code",
    "get_experiment_output", "get_experiment_metric_data", "get_experiment_details",
    "list_projects", "get_project_details", "get_session_info",
    "get_all_experiments_summary", "validate_project", "get_experiment_summary",
    "get_experiment_training_progress", "get_experiment_parameters", "get_project_tags",
    "get_project_logged_item_names", "find_tagged_experiments", "query_experiments",
    "experiment_spreadsheet", "get_experiment_assets", "analyze_experiment_asset",
    "list_views", "get_javascript_panel", "create_javascript_panel",
    "update_javascript_panel", "rank_experiments",
}

# Comet JavaScript SDK names (github.com/comet-ml/comet-javascript-sdk,
# docs/api.md and src/charts/BaseChart.js), checked in javascript-*.md files.
# When the SDK bundle is installed (examples/views/javascript/node_modules),
# each name is also confirmed to exist in it.
JS_NAMES = {
    # Comet.Panel / BaseChart
    "setup", "draw", "drawOne", "print", "clear", "select", "getColor", "getOption",
    # Comet.API
    "getVersion", "experimentURL", "experimentMetadata", "experimentTags", "experimentColor",
    "experimentGitMetadata", "experimentGitPatch", "experimentCloudDetails", "experimentModels",
    "experimentModelAssets", "experimentArtifacts", "accountDetails", "workspaces", "projects",
    "projectNotes", "projectMetadata", "projectMetadataByName", "projectColumns", "get",
    "experimentsByProjectName", "experimentsByProjectId", "experimentHtml", "experimentCode",
    "experimentOutput", "experimentInstalledPackages", "experimentSystemDetails", "experimentGraph",
    "experimentImages", "experimentParameters", "experimentMetricsSummary", "experimentOther",
    "experimentName", "experimentMetric", "experimentMetrics", "experimentMetricsForChart",
    "experimentAssets", "experimentAssetDetails", "experimentAssetByName", "experimentCurves",
    "experimentAsset", "store", "getFromStore", "getStore", "experimentStop",
}
# Provided by the Comet app's panel sandbox, not the SDK bundle.
JS_APP_NAMES = {"plot"}
JS_BUNDLE = ROOT / "examples/views/javascript/node_modules/@comet-ml/javascript-sdk/build/comet-javascript-sdk.js"

# Variable names the skills use for SDK objects.
RECEIVERS = {"api", "exp", "experiment", "model", "optimizer", "artifact", "logged",
             "existing", "created"}


def sdk_names():
    import comet_ml
    import comet_ml.views
    from comet_ml.api import API, APIExperiment
    from comet_ml.api_objects.view import View
    from comet_ml.api_objects.model import Model
    from comet_ml.artifacts import Artifact, LoggedArtifact
    from comet_ml.experiment import CometExperiment
    from comet_ml.optimizer import Optimizer

    names = set(dir(builtins))
    for obj in (comet_ml, comet_ml.views, API, APIExperiment, Model, Artifact,
                LoggedArtifact, CometExperiment, Optimizer, comet_ml.views.Section, View):
        names.update(n for n in dir(obj) if not n.startswith("__"))
    return names


def resolve(dotted):
    """Import the longest module prefix of `dotted`, then getattr the rest."""
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        module = ".".join(parts[:cut])
        try:
            obj = importlib.import_module(module)
        except ModuleNotFoundError as exc:
            if exc.name and not exc.name.startswith("comet_ml"):
                # An optional framework (torch, tensorflow, ...) is not installed:
                # fall back to looking for the next name in the module's source.
                return _defined_in_source(module, parts[cut:])
            continue
        except ImportError:
            continue
        for attr in parts[cut:]:
            if not hasattr(obj, attr):
                return False
            obj = getattr(obj, attr)
        return True
    return False


def _defined_in_source(module, rest):
    parts = module.split(".") + list(rest)
    for cut in range(len(parts), 0, -1):
        base = ROOT.joinpath(*parts[:cut])
        source = base / "__init__.py" if base.is_dir() else base.with_suffix(".py")
        if source.exists():
            if cut == len(parts):
                return True
            text = source.read_text(encoding="utf-8")
            return re.search(r"\b%s\b" % re.escape(parts[cut]), text) is not None
    return False


def front_matter(text):
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        m = re.match(r"(\w+):\s*(.*)", line)
        if m:
            fields[m.group(1)] = m.group(2).strip()
    return fields


def check_file(path, known, problems):
    rel = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")

    def problem(msg):
        problems.append(f"{rel}: {msg}")

    if path.name == "SKILL.md":
        fields = front_matter(text)
        if fields is None:
            problem("missing front matter")
        else:
            if fields.get("name") != path.parent.name:
                problem(f"front matter name {fields.get('name')!r} != directory {path.parent.name!r}")
            desc = fields.get("description", "")
            if not desc or len(desc) > 1024:
                problem(f"description must be 1-1024 characters (is {len(desc)})")

    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
        if target.startswith(REPO_BLOB):
            if not (ROOT / target[len(REPO_BLOB):]).exists():
                problem(f"link to a file not in this repo: {target}")
        elif target.startswith("http"):
            URLS.setdefault(target, set()).add(str(rel))
        elif not (path.parent / target).exists():
            problem(f"broken link {target}")

    blocks = re.findall(r"```python[^\n]*\n(.*?)```", text, re.S)
    prose = re.sub(r"```.*?```", "", text, flags=re.S)

    for block in blocks:
        try:
            tree = ast.parse(block)
        except SyntaxError as exc:
            problem(f"python block does not parse: {exc.msg} (line {exc.lineno})")
            continue
        local = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("comet_ml"):
                for alias in node.names:
                    if not resolve(f"{node.module}.{alias.name}"):
                        problem(f"from {node.module} import {alias.name}: not found")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("comet_ml") and not resolve(alias.name):
                        problem(f"import {alias.name}: not found")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                owner = node.func.value
                if isinstance(owner, ast.Name) and owner.id in RECEIVERS:
                    if node.func.attr not in known and node.func.attr not in local:
                        problem(f"{owner.id}.{node.func.attr}(): no such SDK method")
        for dotted in re.findall(r"\bcomet_ml(?:\.\w+)+", block):
            if not resolve(dotted.rstrip(".")):
                problem(f"{dotted}: not found")

    javascript = "javascript" in path.name
    for code in re.findall(r"`([^`\n]+)`", prose):
        if javascript:
            for name in re.findall(r"(?<![\w])([a-zA-Z_]\w*)\(", code):
                if name not in JS_NAMES | JS_APP_NAMES and name not in known and name not in MCP_TOOLS:
                    problem(f"`{code}`: {name}() is not a Comet JavaScript SDK name")
            continue
        for dotted in re.findall(r"\bcomet_ml(?:\.\w+)+", code):
            if not resolve(dotted):
                problem(f"`{code}`: {dotted} not found")
        for owner, attr in re.findall(r"\b(\w+)\.(\w+)\(", code):
            if owner in RECEIVERS and attr not in known:
                problem(f"`{code}`: {owner}.{attr}() is not an SDK method")
        for name in re.findall(r"(?<![\w.])([a-z_][a-z0-9_]*)\(", code):
            if name not in known and name not in MCP_TOOLS:
                problem(f"`{code}`: {name}() is neither an SDK name nor a comet-mcp tool")


def check_mcp_tools(files, problems):
    """Check 7: MCP_TOOLS and `tool(arg, ...)` arguments against the installed
    comet-mcp. Return its version, or None when it isn't installed."""
    import importlib.metadata
    import os

    os.environ.setdefault("OTEL_ENABLED", "false")  # no traces.jsonl from comet-mcp
    try:
        import comet_mcp.utils
        # comet-mcp 1.6 asks the server whether it supports paged queries
        # when its tools module is imported, which needs an API key and the
        # network. The answer changes no tool names or arguments, so skip it.
        comet_mcp.utils.supports_paged_queries = lambda: True
        from comet_mcp import tool_loader  # noqa: F401  (registers the tools)
        from comet_mcp.utils import registry
    except ImportError:
        return None
    version = importlib.metadata.version("comet-mcp")
    schemas = {name: info["input_schema"].get("properties", {})
               for name, info in registry._tools.items()}
    for name in sorted(set(schemas) - MCP_TOOLS):
        problems.append(f"MCP_TOOLS: comet-mcp {version} has a tool {name} that is not listed")
    for name in sorted(MCP_TOOLS - set(schemas)):
        problems.append(f"MCP_TOOLS: {name} is not a tool in comet-mcp {version}")
    for path in files:
        prose = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
        for code in re.findall(r"`([^`\n]+)`", prose):
            for name, args in re.findall(r"(?<![\w.])([a-z_][a-z0-9_]*)\(([^()]*)\)", code):
                if name not in schemas:
                    continue
                for arg in args.split(","):
                    arg = arg.split("=")[0].strip()
                    if arg and arg != "..." and arg not in schemas[name]:
                        problems.append(f"{path.relative_to(ROOT)}: `{code}`: {name} has no "
                                        f"argument {arg} in comet-mcp {version}")
    return version


URLS = {}


def fetchable(url):
    """GitHub throttles scripted requests for repository pages (503); a file's
    raw URL answers the same question (200 when the file exists, 404 if not)."""
    match = re.match(r"https://github\.com/([^/]+/[^/]+)/blob/([^/]+)/([^#?]+)", url)
    if match:
        return f"https://raw.githubusercontent.com/{match.group(1)}/{match.group(2)}/{match.group(3)}"
    return url


def check_urls(problems):
    for url, where in sorted(URLS.items()):
        request = urllib.request.Request(fetchable(url), method="GET", headers={"User-Agent": "check-skills"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = response.status
        except Exception as exc:  # HTTPError, timeouts
            status = getattr(exc, "code", str(exc))
        if status != 200:
            problems.append(f"{', '.join(sorted(where))}: {url} returned {status}")


def main():
    import comet_ml

    online = "--check-urls" in sys.argv

    known = sdk_names()
    problems = []
    if JS_BUNDLE.exists():
        bundle = JS_BUNDLE.read_text(encoding="utf-8")
        problems += [f"JS_NAMES: {name} not found in the installed JavaScript SDK bundle"
                     for name in sorted(JS_NAMES) if not re.search(r"\b%s\b" % name, bundle)]
    files = sorted(SKILLS.rglob("*.md")) + [ROOT / "AGENTS.md"]
    for path in files:
        check_file(path, known, problems)
    mcp_version = check_mcp_tools(files, problems)
    if online:
        check_urls(problems)
    source = pathlib.Path(comet_ml.__file__).resolve().parent
    print(f"Checked {len(files)} files against {source}"
          + (f", comet-mcp {mcp_version}" if mcp_version
             else " (comet-mcp not installed: MCP tool check skipped)")
          + (f" and {len(URLS)} external links" if online else ""))
    for p in problems:
        print("  " + p)
    if problems:
        print(f"{len(problems)} problem(s)")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
