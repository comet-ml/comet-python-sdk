"""Save the JavaScript panels in ./javascript/ to the "Iris JavaScript panels" view.

The workflow for JavaScript panels:
1. Write each panel as its own .js file: `class MyPanel extends Comet.Panel`.
   An HTML panel can add name.html (its markup) and name.css beside it, and
   declare libraries with `// @resource URL` lines (exact versions).
2. Test it locally against real experiments:
       node javascript/test_panels.mjs --workspace WS --project P javascript/*.js
3. Save it into a view with javascript_panel(code) (this script). The code is
   stored in the view; re-running updates the same view in place.
4. Open the view and check it renders; edit the .js file, repeat.

Panels run in the browser with a project token (read-only access to their own
project and the panel store), and either hand Plotly figures to the page with
this.plot({data, layout}) (scatter, bar, box, violin, parcoords) or render
their own HTML: this.print(html), DOM code, or a library such as d3.
See ../../skills/comet-views/references/javascript-panels.md.

    python javascript_panels.py --dry-run
    python javascript_panels.py

Docs:
    https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/api.md
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/views/
"""

import argparse
import os
import re

import comet_ml
from comet_ml.views import Section, build_view, describe_view, javascript_panel

VIEW_NAME = "Iris JavaScript panels"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "javascript")

# (file, panel title), by section.
CHARTS = [
    ("metric_curves.js", "Loss curves"),
    ("final_metric_bars.js", "Final val_accuracy"),
    ("metric_by_parameter.js", "Final val_loss by penalty"),
]
TABLES = [
    ("leaderboard.js", "Leaderboard"),
    ("per_class_report.js", "Per-class report"),
]
HTML = [
    ("html_sparklines.js", "Sparklines (HTML)"),
    ("d3_scatter.js", "alpha vs val_loss (d3)"),
]


def panel_parts(file_name):
    """The panel's code, HTML, CSS and resources: name.js, name.html, name.css,
    and `// @resource URL` lines in the code (the same files test_panels.mjs reads)."""
    def read(extension, default=None):
        path = os.path.join(HERE, file_name[: -len(".js")] + extension)
        if not os.path.exists(path):
            return default
        with open(path, encoding="utf-8") as source:
            return source.read()

    code = read(".js")
    if "class MyPanel extends Comet.Panel" not in code:
        raise SystemExit(f"{file_name}: a JavaScript panel must define class MyPanel extends Comet.Panel")
    resources = re.findall(r"^\s*//\s*@resource\s+(\S+)", code, re.M)
    return code, read(".html", '<div id="chart-mount"></div>'), read(".css", ""), resources


def panel(file_name, title):
    code, html, css, resources = panel_parts(file_name)
    return javascript_panel(code, html=html, css=css, resources=resources, name=title)


def make_view():
    return build_view(VIEW_NAME, sections=[
        Section("Charts", [panel(f, t) for f, t in CHARTS], columns=3, height=2),
        Section("Tables", [panel(f, t) for f, t in TABLES], columns=2, height=2),
        Section("HTML panels", [panel(f, t) for f, t in HTML], columns=2, height=2),
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--dry-run", action="store_true", help="print the view, save nothing")
    args = parser.parse_args()

    view = make_view()
    if args.dry_run:
        print(describe_view(view))
        return

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    existing = next((v for v in api.get_views(workspace, args.project) if v.name == VIEW_NAME), None)
    if existing is None:
        saved, action = api.create_view(workspace, args.project, view), "created"
    else:
        view.template_id = existing.template_id
        saved, action = api.update_view(workspace, args.project, view), "updated"
    if saved is None:
        raise SystemExit(f"Saving the view failed ({action}).")

    # Check: every panel is stored with the code, HTML, CSS and resources from its files.
    check = next(v for v in api.get_views(workspace, args.project) if v.template_id == saved.template_id)
    stored = {p["chartName"]: p["code"] for s in check.v3["sections"] for p in s["panels"]}
    for file_name, title in CHARTS + TABLES + HTML:
        code, html, css, resources = panel_parts(file_name)
        got = stored.get(title) or {}
        assert got.get("code") == code, f"{title}: stored code differs from {file_name}"
        assert got.get("html") == html and got.get("css") == css, f"{title}: HTML or CSS differs"
        assert [r["url"] for r in got.get("resources", [])] == resources, f"{title}: resources differ"
    print(describe_view(check))
    print(f"summary: view={VIEW_NAME!r} {action} panels={len(stored)} template_id={saved.template_id} "
          f"url={api.server_url}/{workspace}/{args.project}/view/{saved.template_id}/panels")


if __name__ == "__main__":
    main()
