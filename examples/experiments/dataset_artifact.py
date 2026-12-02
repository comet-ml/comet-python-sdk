"""Log the iris dataset as a new version of the `iris-dataset` Artifact.

Best practice: log a dataset once, when it changes, and have training
consume it by version (see train.py). Never re-upload it on every run.

    python dataset_artifact.py [--project NAME]

Docs:
    https://www.comet.com/docs/v2/guides/artifacts/using-artifacts/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Artifact/
"""

import argparse
import os

import comet_ml
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

ARTIFACT_NAME = "iris-dataset"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    args = parser.parse_args()

    iris = load_iris(as_frame=True)
    frame = iris.frame.rename(columns={"target": "label"})
    train, val = train_test_split(frame, test_size=0.2, random_state=0, stratify=frame["label"])

    # Artifacts are logged through an experiment, which records who made the version.
    experiment = comet_ml.start(
        workspace=args.workspace,
        project_name=args.project,
        experiment_config=comet_ml.ExperimentConfig(name="iris-dataset-upload", tags=["dataset"]),
    )
    logged = None
    try:
        folder = os.path.join(".comet-data", "upload")
        os.makedirs(folder, exist_ok=True)
        artifact = comet_ml.Artifact(
            name=ARTIFACT_NAME,
            artifact_type="dataset",
            metadata={"rows_train": len(train), "rows_val": len(val), "source": "sklearn.load_iris"},
        )
        for split, data in (("train", train), ("val", val)):
            path = os.path.join(folder, f"{split}.csv")
            data.to_csv(path, index=False)
            artifact.add(path, logical_path=f"{split}.csv")
        logged = experiment.log_artifact(artifact)  # new version; files upload in the background
    finally:
        experiment.end()  # waits for the upload to finish
    print(f"summary: artifact={ARTIFACT_NAME}:{logged.version} url={experiment.url}")


if __name__ == "__main__":
    main()
