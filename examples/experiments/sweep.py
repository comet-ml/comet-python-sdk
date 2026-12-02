"""Bayesian hyperparameter sweep over train.py's train_model with the Comet Optimizer.

Best practices: say how many runs a sweep creates before starting it
(`--max-combo`); tag every trial `sweep` and `sweep=<id>` so this sweep's
trials can be found later; one experiment per trial, ended in `finally`.

    python sweep.py [--max-combo 6] [--project NAME]

Docs:
    https://www.comet.com/docs/v2/guides/optimizer/quickstart/
    https://www.comet.com/docs/v2/guides/optimizer/configure-optimizer/
"""

import argparse
import os

import comet_ml

from train import MODEL_NAME, experiment_name, train_model


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--max-combo", type=int, default=6, help="number of trials (= experiments)")
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    args = parser.parse_args()

    config = {
        "algorithm": "bayes",
        "parameters": {
            "alpha": {"type": "float", "min": 1e-5, "max": 1e-1, "scalingType": "loguniform"},
            "epochs": {"type": "integer", "min": 5, "max": 40},
            "penalty": {"type": "categorical", "values": ["l2", "l1", "elasticnet"]},
        },
        "spec": {"metric": "val_loss", "objective": "minimize", "maxCombo": args.max_combo},
    }
    optimizer = comet_ml.Optimizer(config)
    sweep_tag = f"sweep={optimizer.get_id()}"
    print(f"Sweep {optimizer.get_id()}: up to {args.max_combo} experiments in {args.project}")

    best = None
    for experiment in optimizer.get_experiments(
        workspace=args.workspace, project_name=args.project, auto_param_logging=False,
    ):
        try:
            experiment.set_name(experiment_name(f"{MODEL_NAME}-sweep"))
            experiment.add_tags(["iris", "framework=sklearn", "sweep", sweep_tag])
            _, metrics, _ = train_model(
                experiment,
                alpha=experiment.get_parameter("alpha"),
                epochs=experiment.get_parameter("epochs"),
                penalty=experiment.get_parameter("penalty"),
            )
            if best is None or metrics["val_loss"] < best[0]:
                best = (metrics["val_loss"], experiment.get_key(), experiment.url)
        finally:
            experiment.end()

    if best:
        print(f"summary: sweep={optimizer.get_id()} tag={sweep_tag} "
              f"best_val_loss={best[0]:.4f} best_key={best[1]} url={best[2]}")


if __name__ == "__main__":
    main()
