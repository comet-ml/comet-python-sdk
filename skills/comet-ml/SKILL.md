---
name: comet-ml
description: Reference for the Comet ML Python SDK (comet_ml) - credentials and configuration, self-hosted servers, the object model (Experiment, API, APIExperiment, View, Artifact, Model), and how to look up exact signatures in the SDK source. Use for "how do I configure comet", "which comet_ml class does X", "what's the signature of log_X", "is my Comet key set up". For running experiments use comet-experiments; for views and panels use comet-views; for answering questions from Comet data use comet-query; for the model registry use comet-registry.
compatibility: Written against comet_ml 3.59.0. Works with any Agent Skills host (Claude Code, Cursor, Codex, Copilot). A reference - needs no Comet connection to read.
metadata:
  sdk_version: "3.59.0"
---

# Comet ML SDK reference

Comet Experiment Management tracks ML runs (parameters, metrics, assets,
models), organizes them into workspaces and projects, and shows them in
configurable dashboard views. `comet_ml` is its Python SDK.

## Object model

| Object | What it is | Get one with |
| --- | --- | --- |
| `Experiment` | A run you are **writing** to | `comet_ml.start(...)` |
| `API` | Client for **reading and managing** a server | `comet_ml.API()` |
| `APIExperiment` | A logged run you are **reading** (or patching) | `api.get_experiment(ws, project, key_or_name)`, `api.get_experiments(...)`, `api.query(...)` |
| `View` | A saved dashboard layout | `comet_ml.views.build_view(...)`, `api.get_views(ws, project)` |
| `Artifact` / `LoggedArtifact` | Versioned dataset or file bundle | `comet_ml.Artifact(name, type)`, `experiment.get_artifact(name)` |
| `Model` | Model registry entry | `api.get_model(ws, model_name)` |

Hierarchy: workspace -> project -> experiment. An experiment is identified by
its 32-character **key**. Names are not unique.

## Credentials and configuration

Every setting can be an environment variable, a `~/.comet.config` (or
`./.comet.config`) entry, or a `comet_ml.login(...)` argument. Environment
variables win.

| Variable | Purpose |
| --- | --- |
| `COMET_API_KEY` | API key (required) |
| `COMET_WORKSPACE` | Default workspace |
| `COMET_PROJECT_NAME` | Default project for new experiments |
| `COMET_URL_OVERRIDE` | Self-hosted server, e.g. `https://comet.example.com/clientlib/` |
| `COMET_START_ONLINE` | `false` writes offline experiments to disk |

Rules:

- Never print, log or commit the key. Check it exists without showing it:
  `[ -n "$COMET_API_KEY" ] || grep -q api_key ~/.comet.config 2>/dev/null && echo set || echo missing`.
- If it is missing, ask the user to run `comet login` (interactive) or set
  `COMET_API_KEY`. Do not ask them to paste the key into the chat.
- `api.get_default_workspace()` returns the workspace to use when the user
  names none.
- Automated jobs (CI, schedulers) should use a Comet service-account key, not
  a person's key.

## Looking things up in the source

When this skill sits inside the `comet-ml/comet-python-sdk` repository, the
`comet_ml/` directory next to `skills/` is the exact published source and its
docstrings are the reference. Otherwise read the installed package:
`python -c "import comet_ml, os; print(os.path.dirname(comet_ml.__file__))"`.

| Looking for | File |
| --- | --- |
| `start()` | `comet_start/comet_start.py` |
| `ExperimentConfig` | `comet_start/experiment_config.py` |
| `Experiment.log_*` | `experiment.py` (class `CometExperiment`) |
| `API`, `APIExperiment` | `api.py` |
| Query DSL | `query.py` |
| Views and panels | `views.py`, `api_objects/view.py` |
| Settings | `config/` |

Check the installed version with
`python -c "import comet_ml; print(comet_ml.__version__)"`. Features newer
than the user's version fail with `AttributeError` or `ImportError`: notably
`comet_ml.views` needs 3.59.0 or later.

## Common errors

| Symptom | Likely cause |
| --- | --- |
| `InvalidAPIKey` / 401 | Wrong key, or a cloud key against a self-hosted server (set `COMET_URL_OVERRIDE`) |
| Experiment created in project `general` | No `project_name` and no `COMET_PROJECT_NAME` |
| `end()` hangs on exit | Large uploads still in flight; raise `COMET_TIMEOUT_UPLOAD` or wait |
| Metrics missing from framework runs | `comet_ml` imported after the framework, so autologging could not patch it |

## Documentation

- [Configure the SDK (all settings and env vars)](https://www.comet.com/docs/v2/guides/experiment-management/configure-sdk/)
- [Best practices for experiment management](https://www.comet.com/docs/v2/guides/experiment-management/best-practices/)
- [Python SDK reference: API](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/API/)
- [Python SDK reference: Experiment](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Experiment/)
- [Service accounts for automation](https://www.comet.com/docs/v2/guides/comet-ui/admin-dashboard/service-accounts/)
- [Troubleshooting and FAQ](https://www.comet.com/docs/v2/guides/experiment-management/troubleshooting-and-faq/)
- [Comet MCP server](https://www.comet.com/docs/v2/api-and-sdk/mcp-server/overview/)
