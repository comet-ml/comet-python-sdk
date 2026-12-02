"""Train an iris classifier and track the run in Comet.

Shows the experiment practices in one file:
- `import comet_ml` before the ML framework, `comet_ml.start()`, `end()` in `finally`
- a unique, sortable name; tags for the dimensions people filter on
- hyperparameters once, metrics every epoch with `epoch` and `step`
- the dataset consumed by Artifact version (records lineage)
- a confusion matrix, a per-class table and an image, so views have tables
  and media to show (see ../views/)
- the model saved *with* its preprocessing
- one parseable `summary:` line for agents and scripts

    python train.py [--alpha 0.0001] [--epochs 20] [--penalty l2] [--project NAME]
    COMET_START_ONLINE=false python train.py --no-dataset-artifact   # offline

Docs:
    https://www.comet.com/docs/v2/guides/experiment-management/create-an-experiment/
    https://www.comet.com/docs/v2/guides/experiment-management/log-data/metrics-and-parameters/
    https://www.comet.com/docs/v2/guides/experiment-management/log-data/models/
    https://www.comet.com/docs/v2/guides/experiment-management/log-data/tables/
    https://www.comet.com/docs/v2/guides/experiment-management/log-data/images/
    https://www.comet.com/docs/v2/integrations/ml-frameworks/scikit-learn/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/advanced/running-offline/
"""

import argparse
import datetime
import os

import comet_ml  # before sklearn, so autologging can patch it
import comet_ml.integration.sklearn
import numpy as np
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

MODEL_NAME = "iris-classifier"
DATASET = "iris-dataset"
LABELS = ["setosa", "versicolor", "virginica"]


def experiment_name(model):
    """Unique and sortable without a counter: {model}-{YYYYMMDD}-{HHMMSS} in UTC."""
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{model}-{stamp}"


def load_data(experiment, use_artifact):
    """Read train/val from the dataset Artifact (recording lineage), or from sklearn."""
    if use_artifact:
        logged = experiment.get_artifact(DATASET)  # latest version; links it to this run
        version = str(logged.version)
        path = os.path.join(".comet-data", DATASET, version)
        logged.download(path, overwrite_strategy=True)
        train = pd.read_csv(os.path.join(path, "train.csv"))
        val = pd.read_csv(os.path.join(path, "val.csv"))
        source = f"{DATASET}:{version}"
    else:
        frame = load_iris(as_frame=True).frame.rename(columns={"target": "label"})
        train, val = train_test_split(frame, test_size=0.2, random_state=0, stratify=frame["label"])
        source = "sklearn"
    split = lambda df: (df.drop(columns="label").to_numpy(), df["label"].to_numpy())
    return split(train), split(val), source


def log_evaluation(experiment, y_true, y_pred):
    """Confusion matrix, per-class table and a small image of the matrix."""
    experiment.log_confusion_matrix(y_true=y_true.tolist(), y_predicted=y_pred.tolist(), labels=LABELS)

    precision, recall, f1, support = precision_recall_fscore_support(y_true, y_pred, labels=[0, 1, 2],
                                                                     zero_division=0)
    table = pd.DataFrame({"class": LABELS, "precision": precision.round(3), "recall": recall.round(3),
                          "f1": f1.round(3), "support": support})
    experiment.log_table("per_class_metrics.csv", tabular_data=table, index=False)

    # Any array, PIL image or file path works with log_image (arrays need Pillow).
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).astype(float)
    pixels = (255 * matrix / max(matrix.max(), 1)).astype("uint8")
    experiment.log_image(np.kron(pixels, np.ones((40, 40), dtype="uint8")), name="confusion.png")


def train_model(experiment, alpha, epochs, penalty="l2", use_artifact=True):
    """Train with per-epoch logging. Returns (pipeline, final metrics, dataset source)."""
    (x_train, y_train), (x_val, y_val), source = load_data(experiment, use_artifact)
    experiment.log_parameters({"alpha": alpha, "epochs": epochs, "penalty": penalty,
                               "model": "SGDClassifier"})
    experiment.log_other("dataset", source)

    scaler = StandardScaler().fit(x_train)
    classifier = SGDClassifier(loss="log_loss", alpha=alpha, penalty=penalty, random_state=0)
    classes = np.unique(y_train)
    metrics = {}
    for epoch in range(1, epochs + 1):
        classifier.partial_fit(scaler.transform(x_train), y_train, classes=classes)
        metrics = {
            "train_loss": log_loss(y_train, classifier.predict_proba(scaler.transform(x_train)), labels=classes),
            "train_accuracy": accuracy_score(y_train, classifier.predict(scaler.transform(x_train))),
            "val_loss": log_loss(y_val, classifier.predict_proba(scaler.transform(x_val)), labels=classes),
            "val_accuracy": accuracy_score(y_val, classifier.predict(scaler.transform(x_val))),
        }
        experiment.log_metrics(metrics, epoch=epoch, step=epoch)

    # Save the scaler with the classifier: a registry version must run on raw features.
    pipeline = make_pipeline(scaler, classifier)
    log_evaluation(experiment, y_val, pipeline.predict(x_val))
    comet_ml.integration.sklearn.log_model(experiment, MODEL_NAME, pipeline)
    return pipeline, metrics, source


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--alpha", type=float, default=1e-4)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--penalty", default="l2", choices=["l2", "l1", "elasticnet"])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--no-dataset-artifact", action="store_true",
                        help="load iris from sklearn (required offline: Artifacts need the server)")
    args = parser.parse_args()

    experiment = comet_ml.start(
        workspace=args.workspace,
        project_name=args.project,
        experiment_config=comet_ml.ExperimentConfig(
            name=experiment_name(MODEL_NAME),
            tags=["iris", "framework=sklearn", "baseline"],
            auto_param_logging=False,  # we log the parameters we care about ourselves
        ),
    )
    metrics, source = {}, "none"
    try:
        _, metrics, source = train_model(experiment, args.alpha, args.epochs, args.penalty,
                                         use_artifact=not args.no_dataset_artifact)
    finally:
        experiment.end()
        finals = " ".join(f"{k}={v:.4f}" for k, v in metrics.items())
        print(f"summary: name={experiment.get_name()} key={experiment.get_key()} "
              f"dataset={source} {finals} url={experiment.url}")


if __name__ == "__main__":
    main()
