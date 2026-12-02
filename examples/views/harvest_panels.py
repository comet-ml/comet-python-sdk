"""Collect the code panels on existing views and rebuild them into a "Panel Gallery" view.

Code panels come in four kinds; all can be copied by reading the panel off a
view and rebuilding it with a fresh chartId:
- JavaScript panel, code in the view           -> javascript_panel(...)
- Python panel, code in the view               -> python_panel(code=...)
- Python panel added in the UI (templateId +   -> python_panel(template_id, revision_id)
  revisionId)
- Panel library panel placed in the UI         -> custom_panel(instance_id)
  (instanceId)
The last two cannot be created with an API key, only reused, which is why
harvesting is the way to put "that panel someone built" on your own views.

Best practices: read-only unless --into ... --apply; never save a gallery
from an incomplete scan (it would replace a fuller one); update the gallery
in place on re-runs.

    python harvest_panels.py --projects comet-sdk-examples               # list
    python harvest_panels.py --projects comet-sdk-examples --into comet-sdk-examples --apply

Docs:
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels
"""

import argparse
import hashlib
import json
import os
import sys

import comet_ml
from comet_ml.views import Section, build_view, custom_panel, describe_view, javascript_panel, python_panel


def iter_panels(view):
    """Every panel dict in a view: v3 sections, then the legacy chart_state."""
    for section in (view.v3 or {}).get("sections") or [] if isinstance(view.v3, dict) else []:
        yield from section.get("panels") or []
    try:
        charts = json.loads(view.chart_state or "{}").get("charts", {})
    except ValueError:
        return
    for bucket in charts.values():
        if isinstance(bucket, list):
            yield from (p for p in bucket if isinstance(p, dict))


def digest(value):
    return hashlib.sha1(json.dumps(value, sort_keys=True).encode()).hexdigest()[:10]


def panel_key(panel):
    """(kind, identifier, revision) for a code panel, None for anything else."""
    kind = panel.get("chartType")
    if kind == "custom" and panel.get("instanceId"):
        return ("custom", panel["instanceId"], "")
    if kind == "python" and panel.get("code"):
        return ("python", digest(panel["code"]), "")
    if kind == "python" and panel.get("templateId"):
        return ("python", panel["templateId"], panel.get("revisionId") or "")
    if kind == "javascript" and isinstance(panel.get("code"), dict):
        return ("javascript", digest(panel["code"]), "")
    return None


def rebuild(kind, identifier, panel):
    """A fresh copy of a harvested panel (new chartId)."""
    name = panel.get("chartName", "")
    if kind == "custom":
        return custom_panel(identifier, instance_name=panel.get("instanceName", ""), name=name,
                            default_config=panel.get("defaultConfig", ""))
    if kind == "javascript":
        code = panel["code"]
        return javascript_panel(code.get("code", ""), html=code.get("html", ""), css=code.get("css", ""),
                                resources=code.get("resources", []), name=name or "JavaScript panel")
    if panel.get("code"):
        return python_panel(code=panel["code"], name=name)
    return python_panel(identifier, revision_id=panel.get("revisionId", ""), name=name)


def printable(value):
    """Panel names come from other people's views: escape control characters."""
    text = str(value)
    return text if text.isprintable() else repr(text)[1:-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--projects", nargs="*", help="projects to scan (default: all, up to --limit)")
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--into", help="project to receive the gallery view")
    parser.add_argument("--into-workspace", help="defaults to --workspace")
    parser.add_argument("--name", default="Panel Gallery")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    projects = (args.projects or api.get_projects(workspace))[: args.limit]

    found, unread = {}, []
    for project in projects:
        try:
            views = api.get_views(workspace, project)
        except Exception as error:  # a project can disappear mid-scan
            print(f"  ! {project}: {error}")
            unread.append(project)
            continue
        for view in views:
            if view.name == args.name:
                continue  # don't harvest our own gallery
            for panel in iter_panels(view):
                key = panel_key(panel)
                if key and key not in found:
                    found[key] = (panel, project, view.name)

    print(f"{len(found)} distinct code panel(s) in {len(projects)} project(s) of {workspace}")
    for (kind, identifier, _), (panel, project, view_name) in sorted(found.items()):
        label = panel.get("instanceName") or panel.get("chartName") or "(unnamed)"
        print(f"  {kind:<10} {printable(label):<40} from {project} / {printable(view_name)!r}")

    if not args.into or not found:
        print(f"summary: found={len(found)} scanned={len(projects)} saved=no")
        return

    section = Section("Harvested panels", columns=2, height=2)
    for (kind, identifier, _), (panel, _, _) in sorted(found.items()):
        section.add(rebuild(kind, identifier, panel))
    view = build_view(args.name, sections=[section])
    print(describe_view(view))

    if not args.apply:
        print("Dry run: re-run with --apply to save the gallery.")
        print(f"summary: found={len(found)} scanned={len(projects)} saved=dry_run")
        return
    if unread:
        sys.exit(f"Not saving: {len(unread)} project(s) could not be read: {unread}")

    target_ws = args.into_workspace or workspace
    existing = next((v for v in api.get_views(target_ws, args.into) if v.name == args.name), None)
    try:
        if existing:
            view.template_id = existing.template_id
            saved = api.update_view(target_ws, args.into, view)
        else:
            saved = api.create_view(target_ws, args.into, view)
    except ValueError as error:  # e.g. a library panel id the target workspace lacks
        sys.exit(f"Not saving {args.name!r}: {error}")
    if not saved:
        sys.exit("Saving the gallery failed.")
    if target_ws != workspace:
        print("Note: a Panel library instance belongs to its workspace; copies elsewhere only "
              "work if the panel is shared.")
    print(f"summary: found={len(found)} scanned={len(projects)} saved={'updated' if existing else 'created'} "
          f"url={api.server_url}/{target_ws}/{args.into}/view/{saved.template_id}/panels")


if __name__ == "__main__":
    main()
