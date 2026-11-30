# Salsa
Prototyping an LLM recommendation system based on grocery store inventory

## Repository layout

| Folder | What it holds |
|---|---|
| [`src/salsa/`](src/salsa/) | The Python package |
| &nbsp;&nbsp;`pipeline/` | Dagster pipeline: staging, canonical model, forecasts, summaries, publish |
| &nbsp;&nbsp;`models/` | Pydantic models for the canonical and serving tables |
| &nbsp;&nbsp;`service/` | Shared read-only query layer used by the API and the MCP server |
| &nbsp;&nbsp;`api/` | Read API (FastAPI on Lambda) behind the web page |
| &nbsp;&nbsp;`mcp_server/` | Read-only MCP server for questions from your own AI assistant |
| [`evals/`](evals/) | Evaluations of the LLM summaries |
| [`web/`](web/) | Static web page |
| [`infra/`](infra/) | Deployment: SAM template and IAM |
| [`docs/`](docs/) | Data contract ([schema.md](docs/schema.md)), architecture, customer notes and decisions |

`data/` (datasets) and `local/` (working notes) are kept out of git.

## Development

```sh
pip install -e . --group dev
```

Dependency groups need pip 25.1 or later. Each adds pinned tools for one job:

| Group | Adds | For |
|---|---|---|
| `dev` | ruff | Formatting and linting |
| `data` | kaggle, six | Downloading M5 from Kaggle |
| `notebook` | duckdb, pandas, jinja2, ipykernel | Exploring raw data in a notebook |

Install several at once with `pip install -e . --group dev --group notebook`.
