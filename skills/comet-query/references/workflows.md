# Common question workflows

Each workflow is read-only. "MCP" means the comet-mcp tools; the SDK
equivalents are in [api-reading.md](api-reading.md). Always pass the
workspace and project.

## Compare runs

Input: experiment keys, a tag, a metric condition, or "the latest N".

1. Resolve the runs: `list_experiments` sorted by start time (latest N),
   `find_tagged_experiments` (tag), `query_experiments` (condition). Need at
   least 2. For more than about 8, use `experiment_spreadsheet` and
   summarize the CSV.
2. For each run, in parallel: `get_experiment_summary`,
   `get_experiment_parameters`, `get_experiment_details`.
3. Render two tables: runs (name, short key, tags, URL), then metrics with
   one column per run and the best value per row in bold. Best is max for
   accuracy-like names and min for loss/error-like names; no highlight
   otherwise. Add a delta column only for exactly two runs. Show `-` for
   missing values. Then a table of the parameters that differ.
4. End with one line: which run leads on how many metrics, and whether the
   parameter differences explain it.

## Debug a run

Input: an experiment key, or "latest".

1. Pull in parallel: `get_experiment_details` (did it end cleanly, how long),
   `get_experiment_output` (tracebacks, `COMET WARNING` lines),
   `get_experiment_parameters` (what it actually used),
   `get_experiment_training_progress` with the key metrics (divergence, flat
   curves, NaN), and `get_experiment_code` if behaviour does not match the
   current code.
2. Diagnose in order: crash -> configuration -> data -> training dynamics ->
   code drift.
3. Report one paragraph: the cause, the quoted evidence lines, and the
   smallest next step. Do not edit code or re-run training from here.

## Evaluate a run against thresholds

Input: an experiment and thresholds like `val_acc >= 0.9` (from the user,
or from the repository's agent instructions; never invent them).

1. `get_experiment_summary` for final and best values. Thresholds apply to
   the **final** value (`valueCurrent`) unless the user says otherwise.
2. A metric named in the thresholds but missing from the run fails with value
   `missing`.
3. Report a table (metric, final, threshold, pass/fail), the overall verdict,
   the run URL and its hyperparameters. On pass, registering is the
   comet-registry skill's job; on fail, suggest comparing against a passing
   run.

## Summarize a sweep

1. Find this sweep's trials: `find_tagged_experiments(tag="sweep=<id>")`.
   Plain `sweep` returns every past sweep.
2. `experiment_spreadsheet` for the trial keys, or `get_experiment_summary`
   per trial when there are few.
3. Report the trials table (swept parameters and the objective metric), the
   best trial's name, key and URL, and the parameters to reproduce it.
   Mention that a `parallel_panel` view (comet-views) shows the sweep
   visually.

## Project overview

1. `get_project_details`, and `get_all_experiments_summary` for the
   experiment count and recent results.
2. `get_project_logged_item_names` for the metric and parameter names.
3. `list_experiments` sorted by start time for the newest runs.
4. Report: number of runs, date range, the main metrics with their best
   values and which runs hold them, and the most common tags.
