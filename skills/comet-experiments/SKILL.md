---
name: comet-experiments
description: Add Comet experiment tracking to ML code and run it - create experiments with comet_ml.start(), log parameters, metrics, curves, images, tables, confusion matrices, models and artifacts, use framework autologging (PyTorch, Keras, sklearn, XGBoost, LightGBM, ...), run sweeps with the Comet Optimizer, work offline, and report the experiment URL. Use for "track this training run in Comet", "log metrics to Comet", "add comet_ml to my script", "run an experiment", "sweep these hyperparameters", "register this model". Not for reading past runs (use comet-query) or building dashboards (use comet-views).
compatibility: Written against comet_ml 3.59.0. Needs a Comet API key to log online; COMET_START_ONLINE=false logs offline with no key.
metadata:
  sdk_version: "3.59.0"
---

# Running Comet experiments

Credentials, configuration and source lookup: see the `comet-ml` skill.
Full logging method list: [references/logging.md](references/logging.md).

## Before running anything

1. Check a key is configured without printing it (see `comet-ml`). If none,
   offer offline mode (`COMET_START_ONLINE=false`) or ask the user to run
   `comet login`.
2. Know the target: workspace (default: `api.get_default_workspace()`) and
   project. Never let runs land in `general` by accident.
3. Each run creates a real experiment on the user's server. Confirm before
   launching runs the user did not ask for, and never retry a failed run
   blindly, since a retry creates a second experiment.

## The pattern

```python
import comet_ml  # import before torch/tensorflow/sklearn so autologging can patch them

experiment = comet_ml.start(
    project_name="my-project",
    experiment_config=comet_ml.ExperimentConfig(
        name="resnet50-lr3e-4",
        tags=["baseline", "dataset=v2"],
    ),
)
try:
    experiment.log_parameters({"lr": 3e-4, "batch_size": 64, "epochs": 10})
    for epoch in range(10):
        train_loss = train_one_epoch()
        val_loss, val_acc = evaluate()
        experiment.log_metrics(
            {"train_loss": train_loss, "val_loss": val_loss, "val_acc": val_acc},
            epoch=epoch,
            step=epoch,
        )
    experiment.log_model("resnet50", "model.pt")
finally:
    print("Comet experiment:", experiment.url)
    experiment.end()  # flushes uploads; always call it
```

Key facts:

- `comet_ml.start()` reads key, workspace and server from the environment,
  honours `COMET_START_ONLINE=false`, resumes an experiment when given
  `experiment_key=`, and reuses the running experiment when a notebook cell
  re-runs. Prefer it over constructing `comet_ml.Experiment(...)`.
- `Experiment` is not a context manager. Use `try/finally: experiment.end()`.
- One run = one experiment. A sweep = many experiments.
- `step` is the x-axis of charts; `epoch` drives epoch progress. Pass `step`
  for per-batch metrics, both for per-epoch ones.
- `experiment.get_key()` and `experiment.url` identify the run. Report them
  to the user when the run finishes.
- Use `with experiment.train():`, `with experiment.validate():` and
  `with experiment.test():` to prefix metrics with `train_`, `validate_`,
  `test_` automatically.
- Comet already logs the code, git commit and patch, installed packages,
  command-line arguments, host and GPU info. Do not duplicate them.

## Framework autologging

With `comet_ml` imported first and an experiment started, these log on
their own: Keras/TensorFlow `fit`, PyTorch loss via `backward`, PyTorch
Lightning (`CometLogger`), scikit-learn estimator parameters, XGBoost and
LightGBM eval curves, Hugging Face `Trainer` (via `report_to="comet_ml"`),
fastai, Prophet, SHAP and MLflow runs. Explicit `log_metrics` calls are
still fine alongside it. Turn a source off with `ExperimentConfig`
(`auto_metric_logging=False`, `auto_param_logging=False`, ...).

## Names and tags

- Name runs so they are unique, sortable and readable without a counter, for
  example `{project}-{model}-{YYYYMMDD}-{HHmm}` in UTC. Counters collide once
  runs are archived.
- Tags carry the dimensions people filter on: `key=value` for sortable ones
  (`framework=pytorch`, `dataset=v2`), single words for stages (`baseline`,
  `sweep`). Do not pack them into the name.
- Logging the same metric name twice at the same step overwrites silently.
  If you log metrics yourself next to autologging, use different names or
  turn autologging off.

## Resuming and offline

- Resume: `comet_ml.start(experiment_key=KEY)` appends to an existing run.
- Offline: `COMET_START_ONLINE=false` (or `comet_ml.start(online=False)`)
  writes a zip under `offline_directory`; upload it later with
  `comet upload <file>.zip`. Offline runs cannot log or fetch Artifacts,
  cannot register models, and cannot use the Optimizer. `COMET_MODE=offline`
  is not a setting.

## Models

Save the model **with its preprocessing** (an sklearn `Pipeline`, a
normalization layer, or the statistics inside the file), so a registry
version runs on raw inputs. Then attach it to the run:

```python
experiment.log_model("classifier", "model.pkl")
```

Registering a version in the Model Registry is a separate, team-visible
step covered by the `comet-registry` skill. Do not register unasked, and do
not register every run.

## Datasets as artifacts

```python
artifact = comet_ml.Artifact(name="train-data", artifact_type="dataset")
artifact.add("data/train.csv")            # or artifact.add_remote("s3://...")
experiment.log_artifact(artifact)         # new version

logged = experiment.get_artifact("train-data")  # consume + record lineage
logged.download("data/")
```

## Hyperparameter sweeps

```python
config = {
    "algorithm": "bayes",  # or "grid", "random"
    "parameters": {
        "lr": {"type": "float", "min": 1e-5, "max": 1e-2, "scalingType": "loguniform"},
        "batch_size": {"type": "discrete", "values": [32, 64, 128]},
    },
    "spec": {"metric": "val_loss", "objective": "minimize", "maxCombo": 20},
}
optimizer = comet_ml.Optimizer(config)
sweep_tag = f"sweep={optimizer.get_id()}"
for experiment in optimizer.get_experiments(project_name="my-project"):
    try:
        experiment.add_tags(["sweep", sweep_tag])
        val_loss = train(lr=experiment.get_parameter("lr"),
                         batch_size=experiment.get_parameter("batch_size"))
        experiment.log_metric("val_loss", val_loss)
    finally:
        experiment.end()
```

- Each trial is its own experiment. Tell the user how many runs a sweep will
  create (`maxCombo`) before starting it, and never raise it silently.
- Tag trials with the sweep id so this sweep's trials can be found later
  (plain `sweep` matches every past sweep).
- `get_experiments(**kwargs)` passes its arguments to each experiment, so
  experiment options such as `auto_metric_logging=False` work there.
- `comet_ml.Optimizer(<id>)` on several machines shares one search.
- Summarize a finished sweep with `comet-query`. Show the trials table, the
  best trial's URL and the parameters to reproduce it. Do not register the
  best trial from here.

## Setting up a project for agents

To make a user's ML repository agent-ready (credentials file, MCP server
config, agent instructions, a training-script skeleton), see
[references/project-setup.md](references/project-setup.md).

## Reporting back

End with: experiment name, URL, the final values of the key metrics, and
anything that failed to log. To compare with earlier runs, hand off to
`comet-query`; to build a dashboard for the project, hand off to
`comet-views`.

## Runnable examples

Tested end to end against a Comet server; each prints a `summary:` line and checks its own result.

- [`examples/experiments/dataset_artifact.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/experiments/dataset_artifact.py)
- [`examples/experiments/train.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/experiments/train.py)
- [`examples/experiments/sweep.py`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/experiments/sweep.py)

## Documentation

- [Quickstart](https://www.comet.com/docs/v2/guides/experiment-management/quickstart/)
- [Create an experiment](https://www.comet.com/docs/v2/guides/experiment-management/create-an-experiment/)
- [comet_ml.start() reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/start/)
- [ExperimentConfig reference](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/ExperimentConfig/)
- [Log data (overview)](https://www.comet.com/docs/v2/guides/experiment-management/log-data/overview/)
- [Resume an experiment](https://www.comet.com/docs/v2/guides/experiment-management/resume-experiment/)
- [Running offline](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/advanced/running-offline/)
- [Framework integrations](https://www.comet.com/docs/v2/integrations/overview/)
- [Using artifacts](https://www.comet.com/docs/v2/guides/artifacts/using-artifacts/)
- [Optimizer quickstart](https://www.comet.com/docs/v2/guides/optimizer/quickstart/)
- [Configure the Optimizer](https://www.comet.com/docs/v2/guides/optimizer/configure-optimizer/)
- [Run the Optimizer in parallel](https://www.comet.com/docs/v2/guides/optimizer/run-in-parallel/)

## Anti-patterns

- Importing the ML framework before `comet_ml` (autologging silently does nothing).
- Forgetting `experiment.end()` in scripts (data still uploading is lost).
- Packing hyperparameters into the experiment name instead of `log_parameters` and tags.
- Creating one experiment per epoch or per batch.
- Hardcoding the API key in code or notebooks.
