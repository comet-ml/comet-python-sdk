# Code panels, filters, table settings and view gotchas

Everything here is in `comet_ml/views.py` (factories) and `comet_ml/api.py`
(Panel library calls). Read the docstrings there for arguments not shown.

## The three kinds of code panel

| Kind | Runs | Write it with | Reference |
| --- | --- | --- | --- |
| JavaScript panel (EM) | In the browser, Comet JavaScript SDK | `javascript_panel(code)` | [javascript-panels.md](javascript-panels.md) |
| Python panel (EM) | On a Comet server, as a Streamlit app | `python_panel(code=...)` or the Panel library | below |
| Python panel (MPM) | In the browser, with Pyodide | Not covered here: different runtime and rules | Comet MPM docs |

Prefer built-in panels; write code panels only for what they cannot show.

## Python panels (Experiment Management)

Python panels are Streamlit apps run on a Comet server. Use Streamlit
directly (`st.plotly_chart`, `st.dataframe`, `st.selectbox`, ...). Inside a
panel, `API()` knows which workspace, project and experiments the panel shows:

```python
code = '''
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
        fig.add_trace(go.Scatter(x=metric["steps"], y=metric["values"], mode="lines",
                                 name=result.get("experimentName") or key[:9],
                                 line=dict(color=colors.get(key, {}).get("primary"))))
st.plotly_chart(fig, use_container_width=True)
'''
```

- Panel-context methods on `API` (only inside a panel):
  `get_panel_experiments()`, `get_panel_experiment_keys()`,
  `get_panel_experiment_colors()`, `get_panel_metric_colors()`,
  `get_panel_project_name()`, `get_panel_workspace()`, `get_panel_options()`,
  `get_panel_metrics_names()`, `get_panel_size()`.
- `from comet_ml import ui` (`ui.display`, `ui.dropdown`, ...) is a thin
  wrapper over Streamlit, used throughout the docs examples. Either it or
  Streamlit calls (`st.plotly_chart`, ...) work; pick one style per panel.
- The first load in a session can take most of a minute while the panel's
  server starts.

Two ways to put Python code on a view:

1. Inline: `python_panel(code=code, name="...")`. The code is stored in the view.
2. Panel library: `api.upload_code_panel(workspace, name, code)` returns a
   dict with `templateId`; place it with `python_panel(template_id=...)`.
   On later runs, find it with `api.get_code_panels(workspace)` (match
   `templateName`) and pass `template_id=` to overwrite it in place instead of
   uploading a duplicate. `create_view` / `update_view` copy the library code
   into the view when saving: after re-uploading, save views again.

Other Panel library calls: `api.get_code_panel(panel_id)`,
`api.get_code_panel_source(panel_id)`, `api.download_code_panel_zip(panel_id)`,
`api.upload_code_panel_zip(...)`.

Panels created in the UI are referenced, not written: a UI-made Python panel
is `python_panel(template_id, revision_id)` and a placed Panel library panel
is `custom_panel(instance_id)`. Read those ids off an existing view
(`examples/views/harvest_panels.py`); they cannot be invented.

## Filters (which experiments the view shows)

```python
from comet_ml.views import query_state, any_of, all_of, rule

# (val_accuracy > 0.8) OR (val_loss < 0.3 AND penalty == "l2")
filters = query_state(any_of(
    all_of(rule("val_accuracy", "greater", 0.8)),
    all_of(rule("val_loss", "less", 0.3), rule("penalty", "equal", "l2", source="params")),
))
```

Operators are words: `greater`, `less`, `equal`, `not_equal`, `contains`,
`not_contains`, `is_not_empty`, `begins_with`. Sources: `metrics`, `params`,
`log_other`, `tags`, `metadata`. A symbol such as `">"` is saved without
error and silently ignored by the UI.

## Experiment table and view-wide settings

```python
from comet_ml.views import table_state, global_config

view = build_view(
    "Leaderboard",
    sections=[...],
    table=table_state(columns=["Name", "experimentTags", "val_accuracy", "alpha"],
                      sort_by="val_accuracy", descending=True, page_size=50),
    config=global_config(x_axis="epoch", smoothing=0.3, sample_size=500),
)
```

## Gotchas

- **Unknown option values are ignored silently by the UI**, so the factories
  validate and raise. `transform_y="log"` is a log-scale axis; `"ln"` and
  `"log10"` plot the log of each value.
- **View-wide settings override unlocked panels.** With a `global_config`
  (and on every experiment page), line panels take x-axis, transform,
  smoothing, sample size and outliers from it. Pass `locked=True` to keep a
  panel's own.
- **`create_view` only adds.** A name already in use raises
  `ViewNameTakenError` (both a `ValueError` and a `CometRestApiException`).
  To replace, set the existing view's `template_id` and call `update_view`.
- **Experiment view names are unique across all your projects**, while
  `APIExperiment.get_views()` lists only the current project's.
- **Build a new view object per target.** Every factory mints a fresh
  `chartId`; don't reuse one view object across projects.
- **`as_portable()`** (applied by `create_view`) strips `template_id`,
  `project_id`, `experiment_key`, pinned experiments and the keys embedded in
  `v2`/`v3`, but not experiment keys inside legacy `chart_state`.
- **"Unsaved Changes" views** are the UI's per-user scratch state. They show
  up in `get_views()`; skip them when copying.
- **`auto_generate=True`** lets Comet append auto-generated panels for new
  metrics below your sections; `False` keeps exactly your layout.
- **Panels on absent metrics render empty**, not as errors: read the names
  first. `api.get_query_variables()` can lag minutes behind newly logged
  metric names; the newest runs' `get_metrics_summary()` is current.
- **A new project takes about half a minute** before its panels have data.

## Reading an existing view

```python
from comet_ml.views import describe_view
for v in api.get_views(workspace, project):
    print(describe_view(v))   # v.view_source: "dashboard_template" (project) or "chart_template" (experiment)
```

## Documentation

- [Python panels](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-panel/)
- [Python panel examples](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-panel-examples/)
- [JavaScript panels](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels)
- [Views and panels with the Python SDK](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/)
