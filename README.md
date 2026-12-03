# comet-python-sdk

A read-only copy of the `comet_ml` Python package source as published
on [PyPI](https://pypi.org/project/comet-ml/) (with its built-in crash-report
address removed), plus agent skills for using it.
It is meant for browsing and for coding agents and MCP servers that need to
read the SDK source.

- **Install the SDK:** `pip install comet-ml` (this repo is not an installable package).
- **Docs:** https://www.comet.com/docs/v2/
- **Versions:** each git tag (e.g. `3.59.0`) matches the PyPI release of the
  same version.

## Agent skills

Skills that teach coding agents (Claude Code, Cursor, Codex, Copilot, ...) to
use Comet:

| Skill | For |
| --- | --- |
| [`comet-experiments`](skills/comet-experiments/SKILL.md) | Adding Comet tracking to training code, running experiments and sweeps |
| [`comet-views`](skills/comet-views/SKILL.md) | Building dashboard views and Python/JavaScript panels in code |
| [`comet-query`](skills/comet-query/SKILL.md) | Answering questions from a Comet server's experiments and metrics |
| [`comet-registry`](skills/comet-registry/SKILL.md) | Registering, promoting and loading models |
| [`comet-ml`](skills/comet-ml/SKILL.md) | Shared reference: credentials, configuration, finding APIs in the source |

Install them into your agent:

```bash
npx skills add comet-ml/comet-python-sdk
```

In Claude Code, the `comet` plugin installs the skills together with the
Comet MCP server:

```text
/plugin install comet --marketplace comet-ml/comet-python-sdk
```

They work best with the [Comet MCP server](https://github.com/comet-ml/comet-mcp)
connected (`.mcp.json` in this repo shows the configuration). Set
`COMET_API_KEY` (and optionally `COMET_WORKSPACE`) in the environment, or run
`comet login` once.

Each skill states the SDK version it was checked against, and every sync
checks that the skills only cite APIs present in the new release.

## Examples

[`examples/`](examples/) has small runnable scripts, one best practice each:
datasets as artifacts, training, sweeps, comparing runs, building views,
custom panels, registering and serving models. They double as the skills'
test suite (`python examples/run_examples.py`).

## Repository layout

- `comet_ml/`: generated from each PyPI release. Do not edit.
- `skills/`: the agent skills. `.claude/skills` and `.agents/skills` link here.
- `examples/`: runnable best-practice examples, also the skills' tests.
- `AGENTS.md` (also `CLAUDE.md`): instructions for agents reading this repo.
- `update_repo.py`, `.github/workflows/sync.yml`: the automatic sync from PyPI.
- `scripts/check_skills.py`: checks the skills against the synced SDK.

Issues and pull requests are not accepted here; for help, see
https://www.comet.com/docs/v2/. To report a security issue, see
[SECURITY.md](SECURITY.md).
