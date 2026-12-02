"""Load the model by registry status and predict with it.

Best practices: serving code loads by status (or an explicit version) from
the registry, never from a local file, so promoting a new version in Comet
changes what is served without a code change. The model was saved with its
preprocessing (see train.py), so it takes raw features.

    python predict.py [--status Production]

Docs:
    https://www.comet.com/docs/v2/guides/model-registry/using-model-registry/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Model/
"""

import argparse
import os

import comet_ml
import comet_ml.integration.sklearn
from sklearn.datasets import load_iris

REGISTRY_NAME = "comet-sdk-examples-iris"
LABELS = ["setosa", "versicolor", "virginica"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--status", default="Production")
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    if REGISTRY_NAME not in api.get_registry_model_names(workspace):
        raise SystemExit(f"{REGISTRY_NAME} is not registered. Run register_model.py --yes.")
    versions = api.get_model(workspace, REGISTRY_NAME).find_versions(status=args.status)
    if not versions:
        raise SystemExit(f"No {REGISTRY_NAME} version has status {args.status}. "
                         f"Run register_model.py --promote {args.status} --yes.")
    version = versions[0]

    model = comet_ml.integration.sklearn.load_model(f"registry://{workspace}/{REGISTRY_NAME}:{version}")

    iris = load_iris()
    predictions = model.predict(iris.data)  # raw features: the pipeline scales them
    accuracy = (predictions == iris.target).mean()
    sample = iris.data[:1]
    print(f"{sample.tolist()} -> {LABELS[model.predict(sample)[0]]}")
    assert accuracy > 0.8, f"accuracy {accuracy:.3f} is too low; is the right model loaded?"
    print(f"summary: model={REGISTRY_NAME} version={version} status={args.status} "
          f"accuracy_on_iris={accuracy:.4f}")


if __name__ == "__main__":
    main()
