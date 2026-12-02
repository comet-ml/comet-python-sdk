"""Read a project's views, and one experiment's views, before changing anything.

Best practices: look before you write. `describe_view` prints a readable
outline; `--json` shows every field with the serialized state unpacked.

  API.get_views(ws, project)          project views (the project's view selector)
  APIExperiment.get_views()           views on one experiment's page
  include_workspace_views=True        also views from sibling projects
  include_workspace_project_views     (experiment views) also other projects'

`view_source` tells the two stores apart: "dashboard_template" is a project
view, "chart_template" an experiment view. "Unsaved Changes" views are the
UI's per-user scratch state.

    python inspect_views.py [--project NAME] [--json]

Docs:
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/View/
    https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/
"""

import argparse
import json
import os

import comet_ml
from comet_ml.views import describe_view


def dump(view):
    """Every field of a View, with the serialized JSON blobs unpacked."""
    for field in ("name", "template_id", "project_id", "experiment_key", "view_source",
                  "created_by", "project_default", "last_update", "pinned_experiments"):
        print(f"    {field:<18} {getattr(view, field)!r}")
    for field in ("query_state", "chart_state", "table_state"):
        raw = getattr(view, field)
        if raw:
            print(f"    {field}:\n" + "\n".join("      " + line for line in
                                                 json.dumps(json.loads(raw), indent=2).splitlines()))
    for field in ("v2", "v3"):
        if getattr(view, field):
            print(f"    {field}:\n" + "\n".join("      " + line for line in
                                                 json.dumps(getattr(view, field), indent=2).splitlines()))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--json", action="store_true", help="dump every field of every view")
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()

    project_views = api.get_views(workspace, args.project)
    print(f"== API.get_views({workspace!r}, {args.project!r}): {len(project_views)} project view(s)")
    for view in project_views:
        print(describe_view(view, indent="  "))
        if args.json:
            dump(view)

    widened = api.get_views(workspace, args.project, include_workspace_views=True)
    print(f"\ninclude_workspace_views=True adds {max(0, len(widened) - len(project_views))} "
          "view(s) from other projects in the workspace")

    experiments = api.get_experiments(workspace, args.project, page_size=1,
                                      sort_by="startTime", sort_order="desc")
    experiment_views = []
    if experiments:
        exp = experiments[0]
        experiment_views = exp.get_views()
        print(f"\n== APIExperiment.get_views() on {exp.get_name()}: {len(experiment_views)} view(s)")
        for view in experiment_views:
            print(describe_view(view, indent="  "))
            if args.json:
                dump(view)

    print(f"summary: project={args.project} project_views={len(project_views)} "
          f"experiment_views={len(experiment_views)}")


if __name__ == "__main__":
    main()
