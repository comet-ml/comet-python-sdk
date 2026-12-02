"""Compare Comet experiments: find runs with the query DSL, print final metrics and parameters.

Best practices: name the workspace and project explicitly; "final" means the
last logged value (valueCurrent), and "best" depends on the metric (min for
losses, max for accuracy); mark gaps instead of treating them as zero; link
every run.

    python compare_runs.py                       # the 5 newest iris runs
    python compare_runs.py --tag sweep=<id>      # one sweep's trials
    python compare_runs.py --min-accuracy 0.9    # a metric condition

Docs:
    https://www.comet.com/docs/v2/guides/experiment-management/search-export-data/
    https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/APIExperiment/
"""

import argparse
import os

import comet_ml
from comet_ml.query import Metric, Tag

METRICS = ["val_accuracy", "val_loss", "train_loss"]
PARAMS = ["alpha", "epochs", "penalty"]


def lower_is_better(metric):
    return any(word in metric for word in ("loss", "error"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", default=os.environ.get("COMET_PROJECT_NAME", "comet-sdk-examples"))
    parser.add_argument("--workspace", default=os.environ.get("COMET_WORKSPACE"))
    parser.add_argument("--tag", default="iris")
    parser.add_argument("--min-accuracy", type=float)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    api = comet_ml.API()
    workspace = args.workspace or api.get_default_workspace()

    query = Tag(args.tag)
    if args.min_accuracy is not None:
        query = query & (Metric("val_accuracy") >= args.min_accuracy)
    runs = api.query(workspace, args.project, query)
    runs.sort(key=lambda exp: exp.start_server_timestamp or 0, reverse=True)
    runs = runs[: args.limit]
    if len(runs) < 2:
        print(f"Found {len(runs)} matching run(s); need at least 2 to compare.")
        return

    rows = []
    for exp in runs:
        metrics = {m["name"]: m for m in exp.get_metrics_summary()}
        params = {p["name"]: p["valueCurrent"] for p in exp.get_parameters_summary()}
        rows.append((exp, metrics, params))

    print(f"{len(rows)} runs in {workspace}/{args.project} (tag {args.tag})\n")
    header = ["metric (final)"] + [exp.get_name() for exp, _, _ in rows]
    table = []
    for metric in METRICS:
        values = [float(m[metric]["valueCurrent"]) if metric in m else None for _, m, _ in rows]
        present = [v for v in values if v is not None]
        best = (min if lower_is_better(metric) else max)(present) if present else None
        table.append([metric] + ["-" if v is None else ("*%.4f" if v == best else "%.4f") % v
                                 for v in values])
    for param in PARAMS:
        table.append([param] + [str(p.get(param, "-")) for _, _, p in rows])

    widths = [max(len(str(row[i])) for row in [header] + table) for i in range(len(header))]
    for row in [header] + table:
        print("  ".join(str(cell).ljust(width) for cell, width in zip(row, widths)))
    print("\n* = best (min for losses, max otherwise)\n")
    for exp, _, _ in rows:
        print(f"{exp.get_name()}: {exp.url}")

    scored = [(float(m["val_accuracy"]["valueCurrent"]), exp) for exp, m, _ in rows if "val_accuracy" in m]
    if scored:
        top, leader = max(scored, key=lambda pair: pair[0])
        print(f"summary: runs={len(rows)} leader={leader.get_name()} "
              f"final_val_accuracy={top:.4f} url={leader.url}")


if __name__ == "__main__":
    main()
