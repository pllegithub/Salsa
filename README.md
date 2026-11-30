# Salsa
Prototyping an LLM recommendation system based on grocery store inventory

## Repository layout

| Folder | What it holds |
|---|---|
| [`schema/`](schema/) | The data contract: canonical and serving tables |
| [`pipeline/`](pipeline/) | Dagster pipeline: staging, canonical model, forecasts, summaries, publish |
| [`service/`](service/) | Shared read-only query layer used by the API and the MCP server |
| [`api/`](api/) | Read API (FastAPI on Lambda) behind the web page |
| [`mcp/`](mcp/) | Read-only MCP server for questions from your own AI assistant |
| [`web/`](web/) | Static web page |
| [`evals/`](evals/) | Evaluations of the LLM summaries |
| [`infra/`](infra/) | Deployment: SAM template and IAM |
| [`docs/`](docs/) | Architecture, customer notes and decisions |

`data/` (datasets) and `local/` (working notes) are kept out of git.
