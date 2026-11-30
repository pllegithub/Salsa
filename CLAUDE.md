# Salsa

A mock onboarding of two grocery chains: their files flow through a Dagster pipeline into one
canonical schema, a baseline forecast drives order recommendations, an LLM writes precomputed
summaries, and a read-only API and MCP server serve them. Start with
[docs/architecture.md](docs/architecture.md).

## Where things live

- **Data contract:** [schema/README.md](schema/README.md). It is the source of truth for every
  table and column. Change it first, then the code.
- **Customer-specific rules:** [docs/customers/](docs/customers/) (Fresh Mart, Big Box).
- **Decisions and their reasons:** [docs/decisions.md](docs/decisions.md). Add an entry when you
  settle an open question.

## Rules

- **Customer-specific code lives only in staging.** From the canonical layer on there is one
  shared code path, configured by `dim_customer`. Never branch on a customer id downstream.
- **Every read goes through `service/`.** The API and MCP server never query Postgres directly.
- **DuckDB does the transformation.** Pandas is for notebook display only; it runs out of memory
  on the wide M5 file.
- **Raw data stays in `data/`.** M5 is licensed for non-commercial, academic use: never commit it,
  never serve more than the curated excerpt. FreshRetailNet-50K (CC BY 4.0) needs credit wherever
  it is shown.
- **Fresh Mart units are relative,** not real counts. Label them everywhere.
- **Only build what this weekend's features use.** No speculative columns, flags or tests.
- **Committed files reference only this repo.** `local/` holds private working notes; don't link
  to it or copy its contents into committed files.

## Python

- Follow the `python-standards` skill for all Python; use `dagster-expert` for Dagster APIs.
- The virtualenv is `.venv/` (Python 3.11). On Windows, run tools as `.venv/Scripts/python -m ...`.
- After every edit to a `.py` file, a hook runs `ruff format` and `ruff check --fix`. Fix what it
  reports before moving on.

## Commands

Add each command here when the part that needs it lands (tests, Dagster, deploy).

## Git and PRs

- Small PRs, one per meaningful step, branched from `main`.
- Write every PR title and description with the `pr-description` skill.
- No AI attribution in commits or PRs (set in `.claude/settings.json`).
