"""Register the best iris run's model in the Model Registry, and optionally promote it.

Best practices:
- Register a *finished* run through APIExperiment.register_model, which
  raises if the server rejects the version (Experiment.register_model during
  a run only logs a rejection).
- Always pass a semver `version`: the default is 1.0.0 and duplicates are
  rejected. Bump the patch for a retrain.
- Status is one value per version; Comet does not clear it from the previous
  holder, so promoting to Production also demotes the old Production version.
- Registry changes are team-visible: this script prints its plan and changes
  nothing unless --yes is given.

    python register_model.py                            # show the plan
    python register_model.py --promote Production --yes # register + promote

Docs:
    https://www.comet.com/docs/v2/guides/model-registry/using-model-registry/
    https://www.comet.com/docs/v2/guides/model-registry/model-approval/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Model/
"""

import argparse
import os

import comet_ml
from comet_ml.query import Tag

MODEL_NAME = "iris-classifier"          # the name used with log_model in train.py
REGISTRY_NAME = "comet-sdk-examples-iris"


def best_run(api, workspace, project):
    """The finished iris run with a logged model and the highest final val_accuracy."""
    best = None
    for exp in api.query(workspace, project, Tag("iris")):
        summary = {m["name"]: m for m in exp.get_metrics_summary()}
        if "val_accuracy" not in summary or MODEL_NAME not in exp.get_model_names():
            continue
        score = float(summary["val_accuracy"]["valueCurrent"])
        if best is None or score > best[0]:
            best = (score, exp)
    if best is None:
        raise SystemExit(f"No run in {project} has val_accuracy and a {MODEL_NAME!r} model. Run train.py.")
    return best[1], best[0]


def next_version(api, workspace):
    if REGISTRY_NAME not in api.get_registry_model_names(workspace):
        return "1.0.0", None
    model = api.get_model(workspace, REGISTRY_NAME)
    major, minor, patch = (int(part) for part in model.find_versions()[0].split("."))  # newest first
    return f"{major}.{minor}.{patch + 1}", model


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--experiment-key", help="register this run instead of the best one")
    parser.add_argument("--promote", help="also set this status, e.g. Production")
    parser.add_argument("--yes", action="store_true", help="apply the plan")
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    allowed = api.model_registry_allowed_status_values(workspace)
    if args.promote and args.promote not in allowed:
        raise SystemExit(f"--promote must be one of {allowed}")

    if args.experiment_key:
        exp = api.get_experiment_by_key(args.experiment_key)
        score = None
    else:
        exp, score = best_run(api, workspace, args.project)
    version, model = next_version(api, workspace)
    holders = model.find_versions(status=args.promote) if (model and args.promote) else []

    print(f"Model:   {REGISTRY_NAME} (workspace {workspace})")
    print(f"  REGISTER    {version} from {exp.get_name()} ({exp.id})"
          + (f", final val_accuracy={score:.4f}" if score is not None else ""))
    if args.promote:
        print(f"  SET STATUS  {version}: Development -> {args.promote}")
        for old in holders:
            print(f"  SET STATUS  {old}: {args.promote} -> None")
    if not args.yes:
        print("Plan only; nothing changed. Re-run with --yes to apply.")
        return

    exp.register_model(
        MODEL_NAME,
        registry_name=REGISTRY_NAME,
        version=version,
        status="Development",
        tags=["iris", "example"],
        metadata={"val_accuracy": score, "experiment": exp.get_name()},
    )
    model = api.get_model(workspace, REGISTRY_NAME)
    if args.promote:
        model.set_status(version, args.promote)
        for old in holders:
            model.set_status(old, "None")

    # Check: the new version exists, with the status we expect.
    details = model.get_details(version)
    expected = args.promote or "Development"
    assert details.get("status") == expected, f"status is {details.get('status')!r}, expected {expected!r}"
    if args.promote:
        assert model.find_versions(status=args.promote) == [version], "more than one version holds the status"
    print(f"summary: model={REGISTRY_NAME} version={version} status={details['status']} "
          f"experiment={exp.id} url={api.server_url}/{workspace}/model-registry/{REGISTRY_NAME}")


if __name__ == "__main__":
    main()
