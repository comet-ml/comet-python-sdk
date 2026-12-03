---
name: comet-query
description: Answer questions from a Comet server's data - find, filter and compare experiments, read metrics, curves, hyperparameters, tags, system info, logs, code and assets, list projects and workspaces, and look up registered models. Uses the Comet MCP server when connected, else comet_ml.API scripts. Use for "which run had the best val accuracy", "compare these experiments", "what learning rate did run X use", "show me the loss curve", "how many experiments are in project Y", "what changed between the last two runs", "which model version is in production". Read-only. Not for logging new runs (use comet-experiments) or building dashboards (use comet-views).
compatibility: Written against comet_ml 3.59.0 and comet-mcp 1.6 (`rank_experiments` is new in 1.6). Needs a Comet API key with read access.
metadata:
  sdk_version: "3.59.0"
---

# Answering questions from Comet

Credentials and configuration: see the `comet-ml` skill. The query DSL and
more read recipes: [references/api-reading.md](references/api-reading.md).
Step-by-step workflows for comparing runs, debugging a run, checking a run
against thresholds, summarizing a sweep and a project overview:
[references/workflows.md](references/workflows.md).

## Pick the route

1. **Comet MCP connected** (tools named like `list_experiments`,
   `get_experiment_summary`): use the tools. The ones this skill uses are
   read-only, cached, and keep large data out of the conversation.
2. **No MCP, or no tool for the question**: write a short Python script with
   `comet_ml.API()` and run it. Print only what answers the question.

Always pass the workspace and project explicitly. Without them, MCP tools
fall back to the default workspace and project `general`. When the user names
neither, get the default with `get_default_workspace` (MCP) or
`api.get_default_workspace()`, and list projects to confirm.

## MCP tools by question

| Question | Tool |
| --- | --- |
| Which projects exist? | `list_projects(workspace)` |
| Best / worst / top N runs by a metric | `rank_experiments(project_name, metric_names, workspace, ...)` (comet-mcp 1.6+) |
| Latest runs | `list_experiments(workspace, project_name, ...)` sorted by start time |
| Runs with a tag | `find_tagged_experiments(tag, workspace, project_name)` |
| Runs matching a metric/param condition | `query_experiments(...)` |
| Which metric/param names exist? | `get_project_logged_item_names(workspace, project_name)` |
| Final and best values for one run | `get_experiment_summary(experiment_id)` |
| Hyperparameters | `get_experiment_parameters(experiment_id)` |
| Name, tags, URL, status | `get_experiment_details(experiment_id)` |
| Curves across runs | `get_experiment_metric_data(experiment_ids, metric_names, x_axis)` |
| Training progress | `get_experiment_training_progress(experiment_id, metric_names)` |
| Many runs as a table | `experiment_spreadsheet(...)` (writes a CSV resource) |
| Logs / code | `get_experiment_output`, `get_experiment_code` |
| Assets | `get_experiment_assets`, `analyze_experiment_asset` |
| Views on a project | `list_views(project_name, workspace)` |

Issue independent calls together. Check exact arguments in the tool schema.

## SDK route

```python
import comet_ml
from comet_ml.query import Metric, Parameter, Tag

api = comet_ml.API()
ws = api.get_default_workspace()

# Find runs: conditions combined with & (use api.search for | and paging)
runs = api.query(ws, "my-project",
                 (Metric("val_acc") > 0.9) & (Parameter("optimizer") == "adam"))

# Compare: summaries hold last/min/max per metric
for exp in runs:
    summary = {m["name"]: m for m in exp.get_metrics_summary()}
    params = {p["name"]: p["valueCurrent"] for p in exp.get_parameters_summary()}
    print(exp.get_name(), exp.url,
          summary["val_acc"]["valueMax"], params.get("lr"))
```

| Need | Call |
| --- | --- |
| One run by key | `api.get_experiment_by_key(key)` |
| One run by name | `api.get_experiment(ws, project, name)` |
| All runs in a project | `api.get_experiments(ws, project, sort_by=..., sort_order=...)` |
| Metric and parameter names in a project | `api.get_query_variables(ws, project)` |
| Curves for many runs as a DataFrame | `api.get_metrics_df(keys, ["val_loss"], x_axis="step")` |
| Full metric history for one run | `exp.get_metrics("val_loss")` |
| Tags, logs, code, system info | `exp.get_tags()`, `exp.get_output()`, `exp.get_code()`, `exp.get_system_details()` |
| Assets | `exp.get_asset_list()`, `exp.get_asset_by_name(name)` |
| Registry | `api.get_registry_model_names(ws)`, `api.get_registry_model_details(ws, name)`, `api.get_model(ws, name)` |

## Answering well

- "Best" depends on the metric: max for accuracy-like names, min for
  loss/error-like names. Say which you used.
- Summaries give `valueMax`, `valueMin`, `valueCurrent` (last). "Final" means
  `valueCurrent`, not the max.
- Link every experiment you cite (`exp.url` or the URL from
  `get_experiment_details`).
- Name gaps: a metric missing from some runs is information, not zero.
- For more than about 8 runs, summarize a table or CSV instead of pasting
  everything.
- Runs in different projects may not be comparable. Say so when mixing them.

## Stay read-only

This skill never changes data. Deleting, archiving, moving, renaming,
tagging, or editing registry stages are writes: confirm with the user first,
and do not do them as a side effect of answering a question.

## Runnable examples

Tested end to end against a Comet server; each prints a `summary:` line and checks its own result.

- [`examples/query/compare_runs.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/query/compare_runs.py)

## Documentation

- [Search and export data](https://www.comet.com/docs/v2/guides/experiment-management/search-export-data/)
- [API reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/API/)
- [APIExperiment reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/APIExperiment/)
- [Comet MCP server](https://www.comet.com/docs/v2/api-and-sdk/mcp-server/overview/)
