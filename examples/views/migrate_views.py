"""Copy views between projects, workspaces or accounts.

Best practices:
- Dry run by default; pass --apply to write.
- create_view applies View.as_portable(), which strips the source's ids
  (template_id, project_id, experiment_key, pinned experiments), so a view
  read from one project can be saved in another. It does not rewrite
  experiment keys inside legacy chart_state: a panel pinned to a run needs
  fixing by hand.
- Safe to re-run: views the destination already has are skipped.
- Skip the UI's "Unsaved Changes" scratch views unless asked.
- Experiment view names are unique per account: a copy within one account
  is renamed "NAME (SOURCE-PROJECT)".
- API keys come from the environment (COMET_SRC_API_KEY, COMET_DST_API_KEY),
  never the command line, where shell history and other users can see them.

    python migrate_views.py --src-project A --dst-project B           # dry run
    python migrate_views.py --src-project A --dst-project B --apply
    python migrate_views.py ... --dst-workspace OTHER --experiment-views --match Iris --apply

Docs:
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/View/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
"""

import argparse
import os
import sys

import comet_ml
from comet_ml.exceptions import ViewNameTakenError
from comet_ml.views import describe_view

TRANSIENT_NAMES = {"Unsaved Changes"}


def wanted(view, args):
    if not args.include_transient and view.name in TRANSIENT_NAMES:
        return False
    return not args.match or args.match.lower() in view.name.lower()


def copy_experiment_view(target, view, src_project, present):
    """Create `view` on `target`; rename once if the name is taken elsewhere."""
    for name in (view.name, f"{view.name} ({src_project})"):
        if name in present:
            return "skipped", name
        view.name = name
        try:
            return ("ok" if target.create_view(view) else "failed"), name
        except ViewNameTakenError:
            continue  # taken in another project of this account
    return "skipped", view.name


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    default_ws = os.environ.get("COMET_WORKSPACE")
    parser.add_argument("--src-workspace", default=default_ws)
    parser.add_argument("--src-project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--dst-workspace", default=None, help="defaults to --src-workspace")
    parser.add_argument("--dst-project", required=True)
    parser.add_argument("--match", help="only views whose name contains this")
    parser.add_argument("--include-transient", action="store_true", help="also copy 'Unsaved Changes'")
    parser.add_argument("--experiment-views", action="store_true",
                        help="also copy the newest experiment's experiment views")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    src_key, dst_key = os.environ.get("COMET_SRC_API_KEY"), os.environ.get("COMET_DST_API_KEY")
    source = comet_ml.API(api_key=src_key) if src_key else comet_ml.API()
    destination = comet_ml.API(api_key=dst_key) if dst_key else source
    src_ws = args.src_workspace or source.get_default_workspace()
    dst_ws = args.dst_workspace or src_ws

    project_views = [v for v in source.get_views(src_ws, args.src_project) if wanted(v, args)]
    print(f"== {len(project_views)} project view(s) in {src_ws}/{args.src_project}")
    for view in project_views:
        print(describe_view(view, indent="  "))

    experiment_views = []
    if args.experiment_views:
        runs = source.get_experiments(src_ws, args.src_project, page_size=1,
                                      sort_by="startTime", sort_order="desc")
        if runs:
            # get_views() on an experiment also returns project views; keep the
            # experiment-scoped ones.
            experiment_views = [v for v in runs[0].get_views() if wanted(v, args)
                                and v.view_source == "chart_template" and v.layout_scope() != "project"]
            print(f"== {len(experiment_views)} experiment view(s) on {runs[0].get_name()}")
            for view in experiment_views:
                print(describe_view(view, indent="  "))

    if not args.apply:
        print(f"\nDry run: would copy {len(project_views)} project and {len(experiment_views)} "
              f"experiment view(s) to {dst_ws}/{args.dst_project}. Re-run with --apply.")
        print(f"summary: dry_run project_views={len(project_views)} experiment_views={len(experiment_views)}")
        return

    if destination.get_project(dst_ws, args.dst_project) is None:
        destination.create_project(dst_ws, args.dst_project)
        print(f"created project {dst_ws}/{args.dst_project}")

    copied, skipped, failed = 0, 0, []
    present = {v.name for v in destination.get_views(dst_ws, args.dst_project)}
    for view in project_views:
        if view.name in present:
            print(f"  [skipped] {view.name!r} already exists")
            skipped += 1
            continue
        try:
            ok = destination.create_view(dst_ws, args.dst_project, view)
        except ValueError as error:  # e.g. a Panel library id the destination lacks
            ok, reason = None, error
        print(f"  [{'ok' if ok else 'FAILED'}] {view.name!r}")
        if ok:
            copied += 1
        else:
            failed.append(view.name)

    if experiment_views:
        targets = destination.get_experiments(dst_ws, args.dst_project, page_size=1)
        if not targets:
            print("  no experiments in the destination: experiment views not copied")
        else:
            present = {v.name for v in targets[0].get_views()}
            for view in experiment_views:
                status, name = copy_experiment_view(targets[0], view, args.src_project, present)
                print(f"  [{status}] experiment view {name!r}")
                copied += status == "ok"
                skipped += status == "skipped"
                if status == "failed":
                    failed.append(name)

    print(f"summary: copied={copied} skipped={skipped} failed={len(failed)} "
          f"destination={dst_ws}/{args.dst_project}")
    if failed:
        sys.exit(f"could not create: {failed}")


if __name__ == "__main__":
    main()
