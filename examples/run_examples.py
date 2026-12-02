"""Run the examples in order, as the test suite for the skills.

Every example checks its own result and ends with a `summary:` line; this
fails if any example exits non-zero or prints no summary.

    python run_examples.py --offline   # no server needed (CI): offline training, dry runs
    python run_examples.py             # everything, against your Comet server

The online run creates experiments and views in the `comet-sdk-examples`
project (override with COMET_PROJECT_NAME), copies its views to
`comet-sdk-examples-copy`, uploads the Panel library panel "Iris leaderboard"
and registers versions of the `comet-sdk-examples-iris` model.

Docs:
    https://www.comet.com/docs/v2/guides/experiment-management/configure-sdk/
"""

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# Each step is (script, args...), relative to this folder. The online run
# writes only to the example project, a "-copy" project for the view
# migration, the Panel library panel "Iris leaderboard" and the registry
# model "comet-sdk-examples-iris".
PROJECT = os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples")
JS_PANELS = ["views/javascript/" + name for name in (
    "metric_curves.js", "final_metric_bars.js", "metric_by_parameter.js",
    "leaderboard.js", "per_class_report.js", "html_sparklines.js", "d3_scatter.js")]
ONLINE = [
    ["experiments/dataset_artifact.py"],
    ["experiments/train.py"],
    ["experiments/sweep.py", "--max-combo", "4"],
    ["query/compare_runs.py"],
    ["views/inspect_views.py"],
    ["views/build_view.py"],
    ["views/experiment_view.py"],
    ["views/custom_panels.py"],
    ["views/javascript/test_panels.mjs", "--project", PROJECT, *JS_PANELS],
    ["views/javascript_panels.py"],
    ["views/standardize_workspace.py", "--projects", PROJECT, "--apply", "--update"],
    ["views/harvest_panels.py", "--projects", PROJECT, "--into", PROJECT, "--apply"],
    ["views/migrate_views.py", "--src-project", PROJECT, "--dst-project", PROJECT + "-copy",
     "--experiment-views", "--apply"],
    ["registry/register_model.py", "--promote", "Production", "--yes"],
    ["registry/predict.py"],
]
OFFLINE = [
    ["experiments/train.py", "--no-dataset-artifact"],
    ["views/build_view.py", "--dry-run"],
    ["views/experiment_view.py", "--dry-run"],
    ["views/custom_panels.py", "--dry-run"],
    ["views/javascript/test_panels.mjs", "--syntax-only", *JS_PANELS],
    ["views/javascript_panels.py", "--dry-run"],
]


def node_command(args, env):
    """Node steps test JavaScript panels; they need the SDK bundle installed."""
    folder = os.path.join(HERE, "views", "javascript")
    if not os.path.isdir(os.path.join(folder, "node_modules")):
        subprocess.run(["npm", "install", "--ignore-scripts", "--no-audit", "--no-fund", "--silent"],
                       cwd=folder, check=True)
    files = [os.path.join(HERE, a) if a.endswith(".js") else a for a in args[1:]]
    if "--syntax-only" not in args and "--workspace" not in args:
        import comet_ml  # the runner, not the panels, reads your config
        api = comet_ml.API()
        files = ["--workspace", os.environ.get("COMET_WORKSPACE") or api.get_default_workspace()] + files
        env.setdefault("COMET_API_KEY", comet_ml.get_config()["comet.api_key"] or "")
    return ["node", os.path.join(HERE, args[0])] + files


def run(args, env):
    print(f"\n=== {' '.join(a for a in args if not a.endswith('.js') or a == args[0])}", flush=True)
    env = dict(env)
    if args[0].endswith(".mjs"):
        command = node_command(args, env)
    else:
        command = [sys.executable, "-W", "ignore", os.path.join(HERE, args[0])] + args[1:]
    result = subprocess.run(command, env=env, capture_output=True, text=True, cwd=os.getcwd())
    summaries = [line for line in result.stdout.splitlines() if line.startswith("summary:")]
    dry_run = "--dry-run" in args or "--syntax-only" in args
    if result.returncode != 0 or not (summaries or dry_run):
        print(result.stdout[-3000:])
        print(result.stderr[-3000:])
        print(f"FAILED: {' '.join(args)} (exit {result.returncode})")
        return False
    print("\n".join(summaries) if summaries else result.stdout.strip())
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--offline", action="store_true", help="run only what needs no server")
    args = parser.parse_args()

    env = dict(os.environ)
    steps = ONLINE
    if args.offline:
        steps = OFFLINE
        env["COMET_START_ONLINE"] = "false"
        env.setdefault("COMET_OFFLINE_DIRECTORY", tempfile.mkdtemp(prefix="comet-offline-"))

    failed = [step for step in steps if not run(step, env)]
    print(f"\n{len(steps) - len(failed)}/{len(steps)} examples passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
