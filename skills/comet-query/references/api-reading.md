# Reading Comet data with the SDK

Everything here is in `comet_ml/api.py` (`API`, `APIExperiment`) and
`comet_ml/query.py`. Read the docstrings for arguments not shown.

## The query DSL

```python
from comet_ml.query import Metric, Parameter, Other, Metadata, Environment, Tag

api.query(ws, project, Metric("val_acc") > 0.9)
api.query(ws, project, (Parameter("optimizer") == "adam") & (Metric("val_loss") < 0.3))
api.query(ws, project, Tag("baseline"))
api.query(ws, project, Metric("val_acc").between(0.8, 0.9))
api.query(ws, project, Other("Name").startswith("resnet"))
api.query(ws, project, ~Tag("broken"))
```

- Variables: `Metric`, `Parameter`, `Other` (from `log_other`, including
  `Name`), `Metadata`, `Environment`, `Tag`.
- Operators: `==`, `!=`, `<`, `<=`, `>`, `>=`, plus `.between()`,
  `.contains()`, `.startswith()`, `.endswith()`.
- Combine with `&`; negate with `~`. For OR (`|`) and paging, use
  `api.search(ws, project, expr, page=1, page_size=100)`, which takes the
  same expressions; `api.query()` does not support `|`.
- `None` means NULL and `""` means EMPTY. Datetimes are UTC.
- `api.get_query_variables(ws, project)` lists the names and types you can
  query.
- Add `archived=True` to search archived experiments.

## Experiments

```python
exp = api.get_experiment_by_key(key)
exp = api.get_experiment(ws, project, key_or_name)   # tries the key, then the name
exps = api.get_experiments(ws, project, sort_by="startTime", sort_order="desc",
                           page=1, page_size=20)
for exp in api.gen_experiments(ws, project): ...     # generator for big projects
```

Useful `APIExperiment` reads: `get_name()`, `url`, `get_tags()`,
`get_state()`, `get_metrics_summary()`, `get_parameters_summary()`,
`get_others_summary()`, `get_metrics(name)`, `get_output()`, `get_code()`,
`get_git_metadata()`, `get_installed_packages()`, `get_system_details()`,
`get_asset_list()`, `get_asset_by_name(name)`, `get_model_names()`,
`get_artifact_lineage()`, `get_views()`.

## Metrics in bulk

```python
df = api.get_metrics_df([k1, k2], ["val_loss", "val_acc"], x_axis="step")  # pandas
data = api.get_metrics_for_chart([k1, k2], metrics=["val_loss"], parameters=["lr"])
```

`get_metrics(name)` on one experiment returns every logged point (dicts with
`metricName`, `metricValue`, `step`, `epoch`, `timestamp`). `metricValue` is
a **string**: convert with `float()` before comparing.

## Projects, workspaces, artifacts

`api.get_workspaces()`, `api.get_projects(ws)`, `api.get_project(ws, project)`,
`api.get_project_notes(ws, project)`, `api.get_artifact_list(ws)`,
`api.get_artifact(ws, name, version=None)`.

## Caching

`API()` caches responses. After logging new data in the same process, call
`api.clear_cache()` before reading it back.

## Documentation

- [Search and export data (query DSL)](https://www.comet.com/docs/v2/guides/experiment-management/search-export-data/)
- [API reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/API/)
- [APIExperiment reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/APIExperiment/)
