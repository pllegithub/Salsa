# Architecture

Two views of the planned system: how data flows from the customers' files to the serving database,
and which services run where. The data model behind them is in
[schema.md](schema.md).

Status: **planned**. Only the one-time dataset download and the walking skeleton (the page,
CloudFront, the API Lambda's `/api/health` and the deploy workflow) exist so far.

## Data flow

```mermaid
flowchart TB
    subgraph SRC["Sources"]
        HF["Hugging Face<br/>FreshRetailNet-50K"]
        KG["Kaggle<br/>M5"]
    end

    RP["Replay script<br/>plays the customers"]

    subgraph LAND["S3 landing zone"]
        LFM["freshmart/<br/>history + daily files"]
        LBB["bigbox/<br/>history + daily files"]
    end

    subgraph DAG["Dagster pipeline"]
        SEN["Sensor<br/>new file"]
        STG["Staging<br/>per customer"]
        CAN["Canonical model<br/>+ checks"]
        MRT["Marts<br/>forecasts, orders, fact sheets"]
        SUM["Summaries<br/>LLM, cached"]
        PUB["Publish"]
    end

    ANT["Anthropic API"]
    PG[("Postgres<br/>serving tables")]

    HF -->|"download once"| RP
    KG -->|"download once"| RP
    RP --> LFM
    RP --> LBB
    LFM --> SEN
    LBB --> SEN
    SEN --> STG
    STG --> CAN
    CAN --> MRT
    MRT --> SUM
    SUM -->|"batch requests"| ANT
    MRT --> PUB
    SUM --> PUB
    PUB --> PG
```

- **Download once:** both datasets are kept locally in gitignored `data/raw/`.
- **Replay:** sends a history file, then one file per day (the last 7 days for each customer).
- **Staging** is the only customer-specific step; see [docs/customers/](customers/).
- **Marts and summaries** cover only the curated subset.
- **Publish** replaces whole partitions, so reruns are safe.
- **Big Box re-runs recent partitions.** Its `is_promo` is settled up to 4 weeks after the fact: a
  price cut is null until the price returns or 4 weeks pass. So each new Big Box price week also
  re-runs the partitions of the 4 weeks before it, from staging through Publish, not just the new
  day's. Fresh Mart's values never change after arrival, so it re-runs only new partitions.

## Service architecture

```mermaid
flowchart TB
    subgraph CLIENTS["Clients"]
        BR(["User's browser"])
        CL(["User's AI assistant"])
    end

    subgraph EDGE["AWS edge"]
        CF["CloudFront"]
        APIGW["API Gateway"]
        WEB[("S3<br/>static site")]
    end

    subgraph APP["AWS VPC, read-only"]
        API["FastAPI<br/>Lambda"]
        MCP["MCP server<br/>Lambda"]
        SVC["service/<br/>shared query layer"]
        PG[("Postgres<br/>RDS")]
    end

    subgraph PIPE["Data pipeline"]
        DG["Dagster + DuckDB<br/>laptop"]
        LAKE[("S3<br/>landing + canonical")]
        ANT["Anthropic API"]
    end

    BR -->|"web + API"| CF
    CL -->|"MCP"| APIGW
    CF -->|"static files"| WEB
    CF -->|"API requests"| API
    APIGW -->|"token, rate limit"| MCP
    API --> SVC
    MCP --> SVC
    SVC -->|"read-only"| PG

    LAKE -->|"files"| DG
    DG -->|"summaries"| ANT
    DG -->|"publish, write role"| PG
```

- **Reads and writes are separate:** only the pipeline writes, and the deployed services read
  through `service/` with a read-only role.
- **No NAT gateway:** the Lambdas only talk to Postgres. Secrets are injected at deploy time.
- **One CloudFront distribution** serves the page and the API, so there are no CORS issues.
- **The user's AI assistant** (any MCP client, such as Claude) pays for its own model calls; the
  MCP server only costs Lambda invocations.
- **Not shown:**
  - GitHub Actions, which deploys with SAM and runs a smoke test;
  - Secrets Manager;
  - the $10 budget alert.
