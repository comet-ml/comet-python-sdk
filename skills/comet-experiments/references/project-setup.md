# Making an ML repository agent-ready for Comet

Add only what the user's repository lacks, and show the diff before writing.
Adapt names and paths to the repository's existing layout.

## 1. Credentials file

`.env.example` (committed) documents the variables; `.env` (gitignored) holds
the values.

```bash
# Comet credentials: https://www.comet.com/account-settings/apiKeys
COMET_API_KEY=
COMET_WORKSPACE=
COMET_PROJECT_NAME=my-project
# Self-hosted Comet only:
# COMET_URL_OVERRIDE=https://comet.example.com/clientlib/
# Log offline (upload later with `comet upload <zip>`):
# COMET_START_ONLINE=false
```

Add `.env` and `.cometml-runs/` to `.gitignore`. For Claude Code, deny agents
reading the secrets in `.claude/settings.json`:

```json
{ "permissions": { "deny": ["Read(./.env)"] } }
```

## 2. Comet MCP server

`.mcp.json` at the repository root:

```json
{
  "mcpServers": {
    "comet-mcp": {
      "command": "uvx",
      "args": ["comet-mcp>=1.5,<2"],
      "env": {
        "COMET_API_KEY": "${COMET_API_KEY}",
        "COMET_WORKSPACE": "${COMET_WORKSPACE}"
      }
    }
  }
}
```

The server reads these from the shell that launches the agent, not from
`.env`: `set -a && source .env && set +a` first (or use direnv). Add
`"COMET_URL_OVERRIDE": "${COMET_URL_OVERRIDE}"` for self-hosted servers.

## 3. Agent instructions

Add a section like this to the repository's `AGENTS.md` (or `CLAUDE.md`):

```markdown
## Comet

- Experiments are tracked in Comet project `<project>` in workspace `<workspace>`.
- Training: `<command>`. Each run creates one Comet experiment and prints its URL.
- Metric names: `<train_loss, val_loss, val_acc, ...>`; higher-is-better: `<val_acc>`.
- Promotion bar: `<val_acc >= 0.9>`.
- Credentials come from `.env`; never print or commit `COMET_API_KEY`.
- Use the Comet MCP tools for questions about past runs; always pass workspace and project.
```

Recording the metric names and the promotion bar here keeps agents from
guessing them in the comet-query, comet-views and comet-registry skills.

## 4. Training script skeleton

```python
import datetime
import os

import comet_ml  # before the ML framework


def experiment_name(model: str) -> str:
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M")
    return f"{os.environ.get('COMET_PROJECT_NAME', 'run')}-{model}-{stamp}"


def main(lr: float = 1e-3, epochs: int = 10) -> None:
    experiment = comet_ml.start(
        experiment_config=comet_ml.ExperimentConfig(
            name=experiment_name("baseline"), tags=["baseline"],
        ),
    )
    try:
        experiment.log_parameters({"lr": lr, "epochs": epochs})
        for epoch in range(epochs):
            ...  # train and evaluate
            experiment.log_metrics({"train_loss": ..., "val_acc": ...}, epoch=epoch, step=epoch)
        experiment.log_model("model", "model.pkl")
    finally:
        print(f"summary: name={experiment.get_name()} url={experiment.url}")
        experiment.end()
```

A single parseable `summary:` line at the end lets agents report a run
without scraping the whole log.

## 5. Datasets

Log the dataset once as an Artifact when it changes, and consume it by
version in training (`experiment.get_artifact(name)`) so each run records
lineage. Data in S3 or GCS stays there: `artifact.add_remote(uri)`.

## 6. CI

Use a Comet **service-account** key as the `COMET_API_KEY` secret, not a
person's key. Keep unit tests credential-free (offline mode or mocks).

## Documentation

- [Configure the SDK](https://www.comet.com/docs/v2/guides/experiment-management/configure-sdk/)
- [Comet MCP server](https://www.comet.com/docs/v2/api-and-sdk/mcp-server/overview/)
- [Service accounts](https://www.comet.com/docs/v2/guides/comet-ui/admin-dashboard/service-accounts/)
- [Best practices](https://www.comet.com/docs/v2/guides/experiment-management/best-practices/)
