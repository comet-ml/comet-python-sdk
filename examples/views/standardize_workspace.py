"""Push one standard view into many projects, built from each project's own metrics.

Best practices:
- A team's house view applied across a workspace should adapt to what each
  project logs, so nobody gets a wall of empty charts.
- Dry run by default; --apply writes; --update replaces an existing
  "Standard" view in place instead of skipping it.
- Name the projects (--projects) when testing; without it, every project in
  the workspace is visited.

    python standardize_workspace.py --projects comet-sdk-examples            # dry run
    python standardize_workspace.py --projects comet-sdk-examples --apply --update
    python standardize_workspace.py --limit 20 --apply                       # whole workspace

Docs:
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
    https://www.comet.com/docs/v2/guides/experiment-management/best-practices/
"""

import argparse
import os

import comet_ml
from comet_ml.views import Section, build_view, global_config, line_panel, scalar_panel, table_state

VIEW_NAME = "Standard"

# (metric, higher is better), in display order. Projects get the ones they log.
STANDARD_METRICS = [
    ("loss", False), ("val_loss", False), ("train_loss", False),
    ("accuracy", True), ("val_accuracy", True), ("train_accuracy", True),
    ("f1", True), ("auc", True),
]
SYSTEM_METRICS = ["sys.cpu.percent.avg", "sys.ram.percent.used", "sys.gpu.0.gpu_utilization"]


def project_metric_names(api, workspace, project):
    """Union of metric names over the project's 5 newest experiments."""
    names = set()
    for exp in api.get_experiments(workspace, project, page_size=5, sort_by="startTime", sort_order="desc"):
        names.update(m["name"] for m in exp.get_metrics_summary() or [] if m.get("name"))
    return names


def make_view(available):
    present = [(name, higher) for name, higher in STANDARD_METRICS if name in available]
    if not present:
        return None
    sections = [
        Section("Key results", columns=3, panels=[
            scalar_panel(name, aggregation="max" if higher else "min") for name, higher in present[:6]]),
        Section("Curves", columns=3, panels=[
            line_panel(name, name=f"{name} over steps", smoothing=0.4) for name, _ in present]),
    ]
    system = [m for m in SYSTEM_METRICS if m in available]
    if system:
        sections.append(Section("System", [line_panel(m, name=m) for m in system], columns=3, expanded=False))
    return build_view(
        VIEW_NAME,
        sections=sections,
        table=table_state(columns=["Name", "experimentTags", "duration"] + [n for n, _ in present],
                          sort_by=present[0][0], descending=present[0][1]),
        config=global_config(smoothing=0.4, sample_size=500),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--projects", nargs="*", help="only these projects (default: all)")
    parser.add_argument("--limit", type=int, help="stop after N projects")
    parser.add_argument("--update", action="store_true", help="replace an existing view in place")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()
    projects = args.projects or api.get_projects(workspace)
    projects = projects[: args.limit] if args.limit else projects
    print(f"{workspace}: {len(projects)} project(s)")

    done = skipped = empty = failed = 0
    for project in projects:
        existing = {v.name: v for v in api.get_views(workspace, project)}
        if VIEW_NAME in existing and not args.update:
            print(f"  {project:<40} already has {VIEW_NAME!r}")
            skipped += 1
            continue
        view = make_view(project_metric_names(api, workspace, project))
        if view is None:
            print(f"  {project:<40} no standard metrics: skipped")
            empty += 1
            continue
        panels = sum(len(s["panels"]) for s in view.v3["sections"])
        if not args.apply:
            print(f"  {project:<40} would {'update' if VIEW_NAME in existing else 'create'} ({panels} panels)")
            done += 1
            continue
        if VIEW_NAME in existing:
            view.template_id = existing[VIEW_NAME].template_id
            ok = api.update_view(workspace, project, view)
        else:
            ok = api.create_view(workspace, project, view)
        print(f"  {project:<40} [{'ok' if ok else 'FAILED'}] {panels} panels")
        done += bool(ok)
        failed += not ok

    print(f"summary: {'applied' if args.apply else 'dry_run'} done={done} already_present={skipped} "
          f"no_metrics={empty} failed={failed}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
