---
name: comet-registry
description: Work with the Comet Model Registry - register a model version from an experiment, list models and versions with their status, tags and source run, promote or demote a version's status (Development, Staging, QA, Production), add or remove tags, and download or load a registered version for serving. Shows current state and asks for confirmation before every change. Use for "register this model", "promote 1.2.0 to production", "what's in production", "tag it champion", "load the production model". Not for logging models to a run (use comet-experiments).
compatibility: Written against comet_ml 3.59.0. Needs a Comet API key with access to the workspace's registry. The Comet MCP server has no registry tools, so this skill uses the SDK.
metadata:
  sdk_version: "3.59.0"
---

# Comet Model Registry

A registered model has **versions** (semver). Each version has one
**status** (by default `None`, `Development`, `Staging`, `QA`, `Production`;
workspaces can change the list) and any number of free-form **tags**.
Deployment pipelines select by status; people slice by tags.

Registry changes are visible to the whole team and can trigger deploy
webhooks. **Show the current state and get an explicit "yes" before every
change.**

## The CLI

`scripts/registry.py` (next to this file) wraps the calls. Use it instead of
`python -c` with interpolated names:

```bash
R=<path to this skill>/scripts/registry.py
python $R list-models
python $R allowed-statuses
python $R list --model NAME                    # every version: status, tags, experimentKey
python $R list --model NAME --status Production
python $R set-status --model NAME --version 1.2.0 --status Staging
python $R add-tag    --model NAME --version 1.2.0 --tag champion
python $R remove-tag --model NAME --version 1.2.0 --tag champion
```

Pass `--workspace WS` (before the command) when it is not `COMET_WORKSPACE`
or the key's default.

## Registering a version

Register from the **finished** run through `APIExperiment`, which raises when
the server rejects the version (`Experiment.register_model` during a run
only logs a rejection):

```python
import comet_ml
api = comet_ml.API()
api.get_experiment_by_key(KEY).register_model(
    "classifier",                 # the name used in experiment.log_model
    version="1.0.3",              # semver; defaults to 1.0.0 and duplicates are rejected
    status="Development",         # one of allowed-statuses
    tags=["baseline"],
    metadata={"dataset": "train-data:2.0.0", "val_acc": 0.97},
)
```

- The model must already be logged on that experiment with `log_model`.
- Pick the next version from `list --model NAME`: patch for a retrain,
  minor for new hyperparameters, major for new data or architecture.
- Register only runs the user chose, typically ones that passed an agreed
  metric threshold (see "Evaluate a run" in the comet-query workflows).

## Promoting (changing status)

1. `list --model NAME` and `allowed-statuses`. Show them as a table.
2. Work out the operations. Comet does **not** clear a status from the
   previous holder: moving `Production` to a new version needs a second
   operation to demote the old one. Ask when the request is ambiguous
   ("tag it for production": status or tag?).
3. If the user wants a gate, check the source run's metrics first
   (`experimentKey` from `list`, then comet-query) and refuse on failure.
4. Show the exact change and wait for "yes":

   ```text
   Model: classifier
     SET STATUS  1.0.3: Development -> Production
     SET STATUS  1.0.2: Production  -> None
     ADD TAG     1.0.3: +release-2026-11
   Pipelines that load status Production pick up 1.0.3 on their next run.
   ```

5. Run one command per operation; stop at the first failure and report what
   did and did not apply. Do not retry a half-applied change.
6. Run `list` again and show the result. If the workspace requires approval,
   `set-status` files a request that an owner approves in the UI. Say so
   rather than reporting the change as done.

## Consuming a version

Load by status or version from the registry, never from a local path:

```python
model = api.get_model(workspace, "classifier")
version = model.find_versions(status="Production")[0]
model.download(version, output_folder=f"models/classifier/{version}")
```

Framework loaders also accept registry URIs (`registry://WS/NAME` for the
latest version, `registry://WS/NAME:VERSION` for one version):
`comet_ml.integration.sklearn.load_model(uri)` returns the estimator;
`comet_ml.integration.pytorch.load_model(uri)` returns a state_dict to pass
to your module's `load_state_dict`. Models must have been logged with the
matching `comet_ml.integration.<framework>.log_model`.

Other `Model` methods: `get_details(version)`, `status(version)`,
`tags(version)`, `get_assets(version)`, `get_version_history(version)`.
`api.download_registry_model` is deprecated; use `Model.download`.

## Runnable examples

Tested end to end against a Comet server; each prints a `summary:` line and checks its own result.

- [`examples/registry/register_model.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/registry/register_model.py)
- [`examples/registry/predict.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/registry/predict.py)

## Documentation

- [Model Registry quickstart](https://www.comet.com/docs/v2/guides/model-registry/quickstart/)
- [Using the Model Registry](https://www.comet.com/docs/v2/guides/model-registry/using-model-registry/)
- [Model approval (statuses and requests)](https://www.comet.com/docs/v2/guides/model-registry/model-approval/)
- [Registry webhooks](https://www.comet.com/docs/v2/guides/model-registry/webhooks/)
- [Model reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Model/)

## Anti-patterns

- Changing a status or tag without the confirmation step.
- Setting a status that is not in `allowed-statuses`.
- Leaving two versions in `Production`.
- Registering every run, or registering without `version=` after the first.
- Re-running a no-op (version already at the target status): say so and stop.
