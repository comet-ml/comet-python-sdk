"""Build the "Iris overview" project view in code, using every built-in panel type.

Best practices:
- Read the project's real metric names first; panels on missing metrics
  render empty instead of failing.
- Build with the comet_ml.views factories, never hand-written JSON. The
  factories validate options: values the UI does not know would be saved and
  silently ignored.
- Create the view once, then update the same view in place (create_view only
  adds, and a name already in use raises ViewNameTakenError).
- A view-wide global_config overrides unlocked line panels' x-axis,
  transform, smoothing and sampling: pass locked=True to keep a panel's own.
- transform_y="log" is a log-scale axis; "ln" and "log10" plot log(value).

    python build_view.py --dry-run [--json]   # print the layout, save nothing
    python build_view.py                      # create or update the view

Run ../experiments/train.py and sweep.py first so the panels have data.

Docs:
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/views/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/overview/
"""

import argparse
import json
import os

import comet_ml
from comet_ml.views import (
    Section,
    all_of,
    any_of,
    bar_panel,
    build_view,
    data_panel,
    describe_view,
    global_config,
    image_panel,
    legend_key,
    line_panel,
    parallel_panel,
    query_state,
    rule,
    scalar_panel,
    scatter_panel,
    table_state,
)

VIEW_NAME = "Iris overview"
NEEDED = ["train_loss", "val_loss", "train_accuracy", "val_accuracy"]
SECTIONS = ["At a glance", "Training curves", "Run comparison", "Media & tables"]


def make_view():
    at_a_glance = Section("At a glance", columns=3, panels=[
        scalar_panel("val_accuracy", aggregation="max", name="Best val accuracy"),
        scalar_panel("val_loss", aggregation="min", name="Lowest val loss"),
        scalar_panel("val_loss", aggregation="count", name="Runs"),
    ])
    curves = Section("Training curves", columns=2, panels=[
        line_panel(["train_loss", "val_loss"], x="epoch", name="Loss: train vs val", smoothing=0.3),
        line_panel(["train_accuracy", "val_accuracy"], x="epoch", name="Accuracy: train vs val"),
        # Log-scale axis and a legend keyed on a hyperparameter; locked, or the
        # view-wide config below would reset transform_y.
        line_panel("val_loss", x="epoch", name="Val loss (log scale), by penalty",
                   transform_y="log", legend=[legend_key("Name"), legend_key("penalty", source="params")],
                   locked=True),
        line_panel("val_accuracy", x="duration", name="Val accuracy over wall-clock", locked=True),
    ])
    comparison = Section("Run comparison", columns=3, panels=[
        bar_panel("val_accuracy", aggregation="last", name="Final val accuracy"),
        bar_panel("val_loss", aggregation="last", plot_type="box", group_by="penalty",
                  name="Val loss spread by penalty"),
        scatter_panel("alpha", "val_loss", params=["alpha"], metrics=["val_loss"], name="alpha vs val loss"),
        scatter_panel("train_loss", "val_loss", z="val_accuracy", name="3D: losses and accuracy"),
        parallel_panel(params=["alpha", "epochs", "penalty"], metrics=["val_loss", "val_accuracy"],
                       target="val_loss", name="Sweep"),
    ])
    media = Section("Media & tables", columns=2, height=2, expanded=False, panels=[
        image_panel(["confusion.png"], name="Confusion matrices"),
        data_panel("per_class_metrics.csv", name="Per-class metrics"),
    ])
    return build_view(
        VIEW_NAME,
        sections=[at_a_glance, curves, comparison, media],
        # Training runs that got somewhere: val_accuracy > 0.8 OR val_loss < 0.3.
        filters=query_state(any_of(all_of(rule("val_accuracy", "greater", 0.8)),
                                   all_of(rule("val_loss", "less", 0.3)))),
        table=table_state(columns=["Name", "experimentTags", "penalty", "alpha", "epochs",
                                   "val_accuracy", "val_loss", "duration"],
                          sort_by="val_accuracy", descending=True, page_size=50),
        config=global_config(x_axis="epoch", smoothing=0.2, sample_size=500),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--dry-run", action="store_true", help="print the view, save nothing")
    parser.add_argument("--json", action="store_true", help="with --dry-run, also print the v3 payload")
    args = parser.parse_args()

    view = make_view()
    if args.dry_run:
        print(describe_view(view))
        if args.json:
            print(json.dumps(view.v3, indent=2))
        return

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()

    # Metric names from the newest runs. (get_query_variables is the project's
    # column index, which can lag minutes behind newly logged metric names.)
    logged = set()
    for exp in api.get_experiments(workspace, args.project, page_size=5, sort_by="startTime", sort_order="desc"):
        logged.update(m["name"] for m in exp.get_metrics_summary() or [])
    missing = [name for name in NEEDED if name not in logged]
    if missing:
        raise SystemExit(f"Not logged in {args.project} yet: {missing}. Run ../experiments/train.py first.")

    existing = next((v for v in api.get_views(workspace, args.project) if v.name == VIEW_NAME), None)
    if existing is None:
        saved, action = api.create_view(workspace, args.project, view), "created"
    else:
        view.template_id = existing.template_id  # keep the same view
        saved, action = api.update_view(workspace, args.project, view), "updated"
    if saved is None:
        raise SystemExit(f"Saving the view failed ({action}).")

    # Check: the saved view has every section we built.
    check = next(v for v in api.get_views(workspace, args.project) if v.template_id == saved.template_id)
    sections = [s["title"] for s in check.v3["sections"]]
    assert sections == SECTIONS, sections
    print(describe_view(check))
    print(f"summary: view={VIEW_NAME!r} {action} template_id={saved.template_id} "
          f"url={api.server_url}/{workspace}/{args.project}/view/{saved.template_id}/panels")


if __name__ == "__main__":
    main()
