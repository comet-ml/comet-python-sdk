"""Write code panels from the SDK: two Python panels and a JavaScript panel on one view.

Prefer built-in panels (build_view.py); write code panels only for what they
cannot show. Experiment Management has two kinds of code panel, and both can
be written from nothing:

- Python panels are Streamlit apps run on a Comet server. Use Streamlit
  (st.plotly_chart, st.dataframe, st.selectbox, ...) or
  `from comet_ml import ui` (ui.display, ...), which wraps Streamlit.
  Inside a panel, API().get_panel_experiment_keys() / get_panel_experiments()
  give the experiments on the view. The first load in a session can take
  most of a minute while the server starts.
- (MPM's Python panels are a different runtime, Pyodide in the browser, with
  different rules; nothing here applies to them.)

On the view below:
- A Python panel with its code in the view: python_panel(code=...).
- A Panel library Python panel: upload_code_panel(...), updated in place by
  templateId on later runs (no duplicates), then python_panel(template_id).
  Saving the view copies the code in, so re-save views after re-uploading.
- A JavaScript panel: class MyPanel extends Comet.Panel, drawing with
  this.plot({data, layout}) (scatter, bar, box, violin, parcoords only).
  The code is stored in the view.

    python custom_panels.py --dry-run
    python custom_panels.py

Docs:
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-panel/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-panel-examples/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels
"""

import argparse
import os

import comet_ml
from comet_ml.views import Section, build_view, describe_view, javascript_panel, python_panel

VIEW_NAME = "Iris custom panels"
LIBRARY_PANEL_NAME = "Iris leaderboard"

# Inline Python (Streamlit) panel: each experiment's val_accuracy curve in its view color.
PYTHON_CODE = """
import plotly.graph_objects as go
import streamlit as st
from comet_ml import API

api = API()
keys = api.get_panel_experiment_keys()
colors = api.get_panel_experiment_colors() or {}
results = api.get_metrics_for_chart(keys, ["val_accuracy"])

fig = go.Figure()
for key, result in results.items():
    for metric in result["metrics"]:
        fig.add_trace(go.Scatter(
            x=metric["steps"], y=metric["values"], mode="lines",
            name=result.get("experimentName") or key[:9],
            line=dict(color=colors.get(key, {}).get("primary")),
        ))
fig.update_layout(margin=dict(l=40, r=10, t=10, b=40), yaxis_title="val_accuracy")
st.plotly_chart(fig, use_container_width=True)
"""

# Panel library Python (Streamlit) panel: experiments ranked by a chosen metric.
LIBRARY_CODE = """
import streamlit as st
from comet_ml import API

api = API()
metric = st.selectbox("Rank by", ["val_accuracy", "val_loss"])
rows = []
for exp in api.get_panel_experiments():
    summary = {m["name"]: m for m in exp.get_metrics_summary()}
    if metric in summary:
        rows.append({"experiment": exp.get_name(),
                     "final " + metric: float(summary[metric]["valueCurrent"])})
rows.sort(key=lambda row: row["final " + metric], reverse=(metric != "val_loss"))
if rows:
    st.dataframe(rows, use_container_width=True)
else:
    st.write("No %s logged yet." % metric)
"""

# JavaScript panel: final val_loss per experiment as bars in each run's color.
JAVASCRIPT_CODE = """
class MyPanel extends Comet.Panel {
  setup() {
    this.options = { metric: "val_loss" };
  }
  async draw(experimentKeys, projectId) {
    this.plot({ data: [], layout: {} });  // empty while loading
    const results = await this.api.experimentMetricsForChart(
      experimentKeys, [this.options.metric]);
    const names = [], values = [], colors = [];
    for (const key of Object.keys(results)) {
      for (const m of results[key].metrics || []) {
        if (!m.values || m.values.length === 0) continue;
        names.push(results[key].experimentName || key.slice(0, 9));
        values.push(m.values[m.values.length - 1]);
        colors.push(this.getColor(key));
      }
    }
    this.plot({
      data: [{ type: "bar", x: names, y: values, marker: { color: colors } }],
      layout: { yaxis: { title: { text: "final " + this.options.metric } } },
    });
  }
}
"""


def library_panel_id(api, workspace):
    """Upload the library panel, or overwrite it if an earlier run uploaded it."""
    existing = next((p for p in api.get_code_panels(workspace)
                     if p.get("templateName") == LIBRARY_PANEL_NAME), None)
    result = api.upload_code_panel(
        workspace, LIBRARY_PANEL_NAME, LIBRARY_CODE,
        template_id=existing["templateId"] if existing else None,
        description="Experiments ranked by final val_accuracy (comet-python-sdk example)",
    )
    return result["templateId"]


def make_view(library_template_id):
    panels = [
        python_panel(code=PYTHON_CODE, name="Python: val_accuracy curves"),
        python_panel(template_id=library_template_id, name=f"Python: {LIBRARY_PANEL_NAME}"),
        javascript_panel(JAVASCRIPT_CODE, name="JavaScript: final val_loss"),
    ]
    return build_view(VIEW_NAME, sections=[Section("Code panels", panels, columns=2, height=2)])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--dry-run", action="store_true", help="print the view, save nothing")
    args = parser.parse_args()

    if args.dry_run:
        for name, code in (("inline", PYTHON_CODE), ("library", LIBRARY_CODE)):
            compile(code, f"{name} python panel", "exec")  # at least it parses
        print(describe_view(make_view("dry-run")))
        return

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    view = make_view(library_panel_id(api, workspace))

    existing = next((v for v in api.get_views(workspace, args.project) if v.name == VIEW_NAME), None)
    if existing is None:
        saved, action = api.create_view(workspace, args.project, view), "created"
    else:
        view.template_id = existing.template_id
        saved, action = api.update_view(workspace, args.project, view), "updated"
    if saved is None:
        raise SystemExit(f"Saving the view failed ({action}).")

    # Check: both Python panels hold their code (the library code was copied in),
    # and the JavaScript panel its class.
    check = next(v for v in api.get_views(workspace, args.project) if v.template_id == saved.template_id)
    panels = [p for s in check.v3["sections"] for p in s["panels"]]
    python_code = [p.get("code") or "" for p in panels if p["chartType"] == "python"]
    assert any("get_panel_experiment_keys" in c for c in python_code), "inline code missing"
    assert any("get_panel_experiments()" in c for c in python_code), "library code not copied in"
    js = [p for p in panels if p["chartType"] == "javascript"]
    assert js and "class MyPanel extends Comet.Panel" in js[0]["code"]["code"], "JS code missing"
    print(describe_view(check))
    print(f"summary: view={VIEW_NAME!r} {action} template_id={saved.template_id} panels={len(panels)} "
          f"url={api.server_url}/{workspace}/{args.project}/view/{saved.template_id}/panels")


if __name__ == "__main__":
    main()
