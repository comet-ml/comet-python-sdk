---
name: comet-views
description: Build and update Comet dashboard views and panels in code with comet_ml.views - project views and per-experiment views made of sections of line, bar, scatter, parallel-coordinates, scalar, image, data-table, Python (Streamlit) and JavaScript panels, plus filters and experiment-table settings - save them with API.create_view / update_view, and inspect, copy, standardize or harvest views across projects. Includes a local test harness for JavaScript panels. Use for "make a dashboard for this project", "add a loss chart to the view", "build a sweep view", "write a custom JavaScript panel", "create a Python panel", "copy this view to another project", "put the same view on every project". Not for logging the data the panels show (use comet-experiments) or for answering questions from the data (use comet-query).
compatibility: Needs comet_ml 3.59.0 or later (comet_ml.views was added in 3.59.0). Saving needs a Comet API key with write access to the project.
metadata:
  sdk_version: "3.59.0"
---

# Building Comet views and panels

A **view** is a saved dashboard layout. Project views show many experiments
(the project page). Experiment views lay out one run's page. A view holds
**sections**; each section holds **panels**. `comet_ml.views` builds views
with no network calls; `API` saves them.

References:
- [references/javascript-panels.md](references/javascript-panels.md):
  writing, testing and saving JavaScript panels (contract, SDK calls, token
  limits, best practices).
- [references/panels.md](references/panels.md): Python (Streamlit) panels,
  filters, table settings, and the gotchas that silently break views.
- The module docstring of `comet_ml/views.py` documents the saved JSON schema.

## Before building

1. `python -c "import comet_ml; print(comet_ml.__version__)"` must be 3.59.0
   or later. Otherwise ask the user to `pip install -U comet-ml`.
2. Panels only show data that exists. Get the real metric and parameter
   names first, using the comet-mcp `get_project_logged_item_names` tool or
   the newest runs' `exp.get_metrics_summary()` (`api.get_query_variables`
   can lag minutes behind new metrics). Do not guess names like `val_loss`
   versus `validation_loss`.
3. Read the existing views (`api.get_views`, `describe_view`) before
   changing any.
4. Saving a view changes what the team sees. Creating a new view is safe;
   overwriting an existing one (`update_view`) needs the user's go-ahead.

## Create a project view

```python
import comet_ml
from comet_ml.views import (
    Section, build_view, line_panel, scalar_panel, parallel_panel, bar_panel,
)

api = comet_ml.API()
workspace = api.get_default_workspace()

view = build_view(
    "Training overview",
    sections=[
        Section("At a glance", [
            scalar_panel("val_acc", aggregation="max", name="Best val acc"),
            scalar_panel("val_loss", aggregation="min", name="Best val loss"),
        ]),
        Section("Curves", [
            line_panel(["train_loss", "val_loss"], x="step", smoothing=0.6),
            line_panel("val_acc"),
        ], columns=2),
        Section("Sweep", [
            parallel_panel(params=["lr", "batch_size"], metrics=["val_loss"],
                           target="val_loss"),
            bar_panel("val_acc", aggregation="max"),
        ], columns=2),
    ],
)
created = api.create_view(workspace, "my-project", view)
```

- `Section(title, panels, columns=3, expanded=True, height=1)` flows panels
  left to right in 1, 2 or 3 columns; `height` is 1 to 3 grid rows.
- `create_view` raises `ViewNameTakenError` if the project already has a
  view with that name. Choose a new name or update instead.
- Report the project URL so the user can open the view.

## Update a view in place

```python
existing = next(v for v in api.get_views(workspace, "my-project")
                if v.name == "Training overview")
view = build_view("Training overview", sections=[...])
view.template_id = existing.template_id
api.update_view(workspace, "my-project", view)
```

`update_view` replaces the whole layout. Read the current one first with
`comet_ml.views.describe_view(existing)` and keep the panels the user did not
ask to change.

## Experiment views

Same sections and panels, different builder and save call:

```python
from comet_ml.views import Section, build_experiment_view, line_panel

exp = api.get_experiment_by_key(KEY)
view = build_experiment_view("Run layout",
                             sections=[Section("Curves", [line_panel(["loss"])])])
exp.create_view(view)  # or exp.update_view(view) with template_id set
```

Passing a project view to an experiment save call (or the reverse) raises
`ValueError`: the server would store it but render no panels.

## Panel factories

| Factory | Shows |
| --- | --- |
| `line_panel(metric_or_list, x="step", smoothing=0, transform_y=None, legend=None, locked=False)` | Metric curves; `x` can be `"step"`, `"epoch"`, `"duration"`, `"wall"` or a metric; `locked=True` keeps its own settings |
| `bar_panel(metric, aggregation="last", plot_type="bar", group_by=None)` | One bar per experiment; `plot_type="box"`/`"violin"` with `group_by=<param>` for distributions |
| `scatter_panel(x, y, z=None, params=, metrics=)` | One point per experiment; `z` makes it 3D |
| `parallel_panel(params, metrics=(), target="")` | Hyperparameter sweeps |
| `scalar_panel(metric, aggregation="last")` | One big number |
| `image_panel(images=(), step=None)` | Logged images across experiments |
| `data_panel(file_name)` | A logged table asset (CSV) |
| `javascript_panel(code, html=, css=, resources=)` | Custom JavaScript, stored in the view |
| `python_panel(code=... or template_id=...)` | Custom Python (Streamlit), rendered server-side |
| `custom_panel(instance_id)` | An existing Panel-library JavaScript panel instance |
| `legend_key(value, label, source)` | Legend entries, e.g. `legend_key("penalty", source="params")` |

Aggregations: `last`, `first`, `min`, `max`, `mean`, `median`, `sum`,
`count`, `stddev` and more (the `Aggregation` type in `views.py` lists them;
an unknown value raises `ValueError`). Prefer built-in panels; use
JavaScript or Python panels only when no built-in panel shows what is needed.

## Across projects

- Copy views between projects, workspaces or accounts:
  `examples/views/migrate_views.py` (`create_view` applies `as_portable()`;
  skip "Unsaved Changes" views; existing names are skipped).
- One house view on many projects, built from each project's own metrics:
  `examples/views/standardize_workspace.py`.
- Reuse code panels found on other views (including UI-made ones that cannot
  be created with an API key): `examples/views/harvest_panels.py`.

All three are dry runs unless given `--apply`. They touch other projects:
confirm the scope with the user first.

## With the Comet MCP server

comet-mcp (1.5 or later) has `list_views`, `create_javascript_panel`,
`get_javascript_panel` and `update_javascript_panel`. Use them for
JavaScript panels when the MCP is connected; use the SDK for everything else
in this skill.

## Runnable examples

Tested end to end against a Comet server; each prints a `summary:` line and checks its own result.

- [`examples/views/inspect_views.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/inspect_views.py): read views before changing them
- [`examples/views/build_view.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/build_view.py): every built-in panel type, filter, table, create-then-update
- [`examples/views/experiment_view.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/experiment_view.py): the layout on each run's own page
- [`examples/views/custom_panels.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/custom_panels.py): Python (Streamlit) panels inline and from the Panel library, plus a JavaScript panel
- [`examples/views/javascript_panels.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript_panels.py): save tested JavaScript panels from .js files
- [`examples/views/javascript/test_panels.mjs`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript/test_panels.mjs): test JavaScript panels locally against real experiments
- [`examples/views/standardize_workspace.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/standardize_workspace.py): one view across many projects
- [`examples/views/harvest_panels.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/harvest_panels.py): collect code panels into a gallery view
- [`examples/views/migrate_views.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/migrate_views.py): copy views between projects or accounts

## Documentation

- [Views and panels with the Python SDK](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/)
- [comet_ml.views reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/views/)
- [View reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/View/)
- [Panels overview](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/overview/)
- [Project panels page](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/project-pages/project-panels-page/)
- [Comet JavaScript SDK](https://github.com/comet-ml/comet-javascript-sdk)

## Anti-patterns

- Inventing metric names instead of reading them from the project.
- Calling `create_view` repeatedly while iterating: each call adds a view.
  Create once, then `update_view`.
- Overwriting a hand-made view without reading it first.
- Hand-writing the view JSON instead of using the factories.
- Saving a JavaScript panel that was never run against real data
  (`test_panels.mjs` catches most failures in seconds).
- Applying any of the Python panel guidance to MPM's Pyodide panels.
