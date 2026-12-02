"""Build "Iris run layout", the view on each iris experiment's own page.

Best practices:
- Experiment views use build_experiment_view (state in view.v2["panels"]);
  project views use build_view (view.v3). Sections and panels are the same;
  saving one scope's view in the other raises ValueError.
- One experiment view serves every run in the project: create it from any
  run and it appears in every run's view selector. Re-running updates it.
- Experiment view names are unique across all your projects, while
  APIExperiment.get_views() lists only this project's; a name taken
  elsewhere raises ViewNameTakenError.
- create_view stamps the experiment key on; never set experiment_key yourself.

    python experiment_view.py --dry-run [--json]
    python experiment_view.py

Docs:
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/APIExperiment/
"""

import argparse
import json
import os

import comet_ml
from comet_ml.exceptions import ViewNameTakenError
from comet_ml.views import (
    Section,
    build_experiment_view,
    data_panel,
    describe_view,
    global_config,
    line_panel,
    scalar_panel,
)

VIEW_NAME = "Iris run layout"


def make_view(name):
    """A layout for reading one run in detail rather than comparing runs."""
    return build_experiment_view(
        name,
        sections=[
            Section("Summary", columns=3, panels=[
                scalar_panel("val_accuracy", aggregation="last", name="Final val accuracy"),
                scalar_panel("val_accuracy", aggregation="max", name="Best val accuracy"),
                scalar_panel("val_loss", aggregation="min", name="Lowest val loss"),
            ]),
            Section("Convergence", columns=2, panels=[
                line_panel(["train_loss", "val_loss"], x="epoch", name="Loss"),
                line_panel(["train_accuracy", "val_accuracy"], x="epoch", name="Accuracy"),
                # Locked, or the page-wide settings reset its transform.
                line_panel("val_loss", x="epoch", name="Val loss, log scale", transform_y="log", locked=True),
            ]),
            Section("Outputs", columns=1, height=2, panels=[
                data_panel("per_class_metrics.csv", name="Per-class metrics"),
            ]),
        ],
        config=global_config(x_axis="epoch"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--name", default=VIEW_NAME)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", help="with --dry-run, also print the v2 payload")
    args = parser.parse_args()

    view = make_view(args.name)
    if args.dry_run:
        print(describe_view(view))
        if args.json:
            print(json.dumps(view.v2, indent=2))
        return

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    experiments = api.get_experiments(workspace, args.project, page_size=1,
                                      sort_by="startTime", sort_order="desc")
    if not experiments:
        raise SystemExit(f"No experiments in {workspace}/{args.project}. Run ../experiments/train.py first.")
    exp = experiments[0]

    existing = next((v for v in exp.get_views() if v.name == args.name), None)
    try:
        if existing is None:
            saved, action = exp.create_view(view), "created"
        else:
            view.template_id = existing.template_id
            saved, action = exp.update_view(view), "updated"
    except ViewNameTakenError as error:
        raise SystemExit(f"{error}\nPick another --name.")
    if saved is None:
        raise SystemExit(f"Saving the view failed ({action}).")

    check = next(v for v in exp.get_views() if v.template_id == saved.template_id)
    assert check.layout_scope() == "experiment", check.layout_scope()
    print(describe_view(check))
    print(f"summary: experiment_view={args.name!r} {action} template_id={saved.template_id} "
          f"url={exp.url}?experiment-tab=panels&viewId={saved.template_id}")


if __name__ == "__main__":
    main()
