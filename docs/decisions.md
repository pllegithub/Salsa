# Decisions

Significant project decisions, newest first. Each entry says what was decided, why, and what was
considered instead. Customer-specific findings behind these decisions are in
[docs/customers/](customers/); the resulting model is in [schema.md](schema.md).

## 2026-11-29 · CloudFront calls the API through a Lambda function URL, with Mangum

- **Decision:** the API Lambda has a function URL with IAM auth, which CloudFront signs through an
  origin access control. FastAPI runs on Lambda through Mangum, packaged as a zip by `sam build`.
- **Why:**
  - A function URL costs nothing beyond the invocations, and with IAM auth only this distribution
    can call it, so the API has no public endpoint of its own.
  - Mangum is a plain dependency in the zip; the Lambda Web Adapter needs a region-specific layer
    and a server process inside the function.
- **Considered:**
  - API Gateway HTTP API: per-request charges and a second public endpoint that bypasses
    CloudFront. Still the plan for the MCP server, which needs a token check and rate limits.
  - Lambda Web Adapter with uvicorn: the same app locally and on Lambda, at the cost above.

## 2026-11-28 · Secrets are injected at deploy time; no NAT gateway

- **Decision:** the API and MCP Lambdas get database credentials and the MCP token through
  CloudFormation's Secrets Manager references when deploying. They never call Secrets Manager while
  running.
- **Why:** the Lambdas sit inside the VPC to reach RDS. A runtime call to Secrets Manager from
  inside the VPC needs a NAT gateway (about $30+ a month) or a paid VPC endpoint. Injected at
  deploy, the Lambdas talk only to RDS.
- **Trade-off:** rotating a secret requires a redeploy. That's acceptable for a demo with a
  handful of secrets.

## 2026-11-28 · Curated subset: about 260 series

- **Decision:**
  - **Fresh Mart:** the 10 busiest stores, about 20 products each: the 10 products all of them
    carry, each store's top sellers, and deliberate eval cases.
  - **Big Box:** `CA_3`, `TX_2` and `WI_2`, with the same 20 high-volume FOODS items in each.
- **Why:**
  - Every served series needs 3 summaries and eval coverage, so about 260 series means about 780
    summaries.
  - Shared products allow cross-store comparisons, on the page and through MCP.
  - High-volume items give meaningful forecasts.
  - A small M5 excerpt respects its license.
- **Considered:**
  - The busiest store in each of 8 cities: more geographic spread, fewer shared products.
  - All 10 Big Box stores: a larger excerpt and many more summaries.
  - A single Big Box store stays the cut-list fallback.

## 2026-11-28 · Fresh Mart giveaway items are flagged and never served

- **Decision:** products that are 100% off on at least 90% of their days get `is_giveaway` = true
  (today: 267 and 589). They're kept in the pipeline but excluded from serving, evals and examples.
- **Why:** they account for 17,185 of the 17,339 rows that are 100% off. They're always free,
  sell about 15 times a normal item, and sell nothing on their rare non-free days. They look like
  gifts handed out with orders, and demand forecasts and order recommendations don't apply to them.
- **Considered:**
  - Serving them with a caveat.
  - Dropping them in staging. That would hide a real finding.

## 2026-11-28 · Action threshold defaults to ±10%

- **Decision:** the recommendation's action is `increase` or `decrease` when `order_qty` differs
  from the last 7 days' units by more than 10%, otherwise `hold`.
- **Status:** a placeholder. It needs investigation: the safety buffer alone puts `order_qty` above
  last week's sales for a steady item, so the threshold may need to compare against the forecast
  instead, or be wider.

## 2026-11-28 · Safety buffer: z = 1.0 for Fresh Mart, 1.65 for Big Box

- **Decision:** `order_qty` = 7-day forecast + z × std dev of daily units × √7, with
  `service_level_z` set to 1.0 for Fresh Mart and 1.65 for Big Box.
- **Why:**
  - Fresh Mart sells perishables, so overstock is waste: accept more stockouts (about 84% coverage
    on paper).
  - Big Box's FOODS keep, so an empty shelf costs more than extra stock (about 95%).
- **Follow-up:** these percentages assume bell-curve demand. The backtest should check actual
  coverage (the share of weeks where the order covered what sold) and adjust if it falls short.

## 2026-11-28 · Forecast adds half the recent trend; last year's sales are not used

- **Decision:** forecast = same-weekday 4-week average × (1 + 0.5 × (last-7-day average ÷
  last-28-day average − 1)). The trend ratio is clipped to 0.5–2.
- **Why:** backtested 7 days ahead from several weekly starting points:

  | Customer | Plain 4-week average | With half the trend | Weeks improved |
  |---|---|---|---|
  | Fresh Mart (5,000 series, 6 weeks) | 34.5% WAPE, −4.8% bias | 32.7%, −3.5% | 6 of 6 |
  | Big Box (high-volume FOODS, 8 weeks) | 43.6%, −0.8% | 43.1%, −0.2% | 7 of 8 |

- **Considered:**
  - Full trend (× the ratio): 32.6% for Fresh Mart, but worse than the baseline for Big Box (44.2%).
  - Same day last year: 66.3% for Big Box, much worse. Single items are too noisy year to year, and
    many grew.
  - 4-week average × last year's seasonal change: 53.2%.
  - Yearly seasonality measured on category or store totals and applied to items is the better
    approach; noted as a next step. Fresh Mart has only 97 days, so it can't use last year at all.

## 2026-11-28 · Real dates; no shared demo calendar

- **Decision:** each customer keeps its own dates (Fresh Mart 2024, Big Box 2016), with its own
  latest `as_of_date`. The replay holds back each customer's last 7 days and sends them as daily
  files: Fresh Mart's eval week, and Big Box's 2016-05-16 to 05-22.
- **Why:**
  - It's honest about the data being public and historical.
  - Holidays stay on their real dates.
  - It removes the date offset, a second date column, and an alignment check.
- **Considered:** shifting both customers by whole weeks onto a shared calendar ending on the demo
  date, so the page reads as "this week". It looks more live, but the daily replay already shows
  the pipeline working.

## 2026-11-28 · Promotions: one definition per customer, skipped in the forecast only where rare

- **Decision:**
  - Fresh Mart: `is_promo` = discount of at least 5%.
  - Big Box: `is_promo` = every day of a temporary price cut, from a cut of at least 10% off the
    previous week until the price is back within 2% of the pre-cut price, if that's within
    4 weeks. Null while a recent cut is unresolved.
  - Forecast history skips promo days only when `dim_customer.skip_promo_days` is true: Big Box yes,
    Fresh Mart no. Unresolved (null) days count as promo days.
- **Why:**
  - Promo days inflate a same-weekday average after the promo ends.
  - Fresh Mart is on promotion 44% of the time, so skipping its promo days would leave too little
    history.
  - About half of Big Box's price cuts revert within 4 weeks; the rest are permanent markdowns and
    shouldn't count as promotions.
- **Considered:**
  - Fresh Mart's `activity_flag`: its meaning is unclear, and flagged rows without a discount sell
    less.
  - Forecasting planned promotions with each item's measured lift: a stretch goal, since it needs a
    promotion calendar from the customer.

## 2026-11-28 · Events are context, not a forecast input

- **Decision:** replace `is_holiday` with `event_name`. Summaries see events in the window and the
  forecast week; the forecast ignores them.
- **Why:**
  - Event effects on FOODS sales are within a few percent on average.
  - Fresh Mart's 97 days contain each holiday once, so no effect can be measured.
  - Fresh Mart's `holiday_flag` mostly marks weekends.
- **Considered:** a per-item event lift for Big Box, which five years of history would support.
  Noted as a next step.

## 2026-11-28 · Infer Big Box stockouts as "unexplained zeros"

- **Decision:** flag zero-sales days whose recent sales rate makes a zero very unlikely (under 1%
  by Poisson), and skip them in the forecast. Summaries call them "unexplained zero-sales days",
  never stockouts.
- **Why:** high-volume FOODS series have 6.4% zero days against about 0.1% expected by chance. Most
  are probably empty shelves, which would drag the forecast down.
- **Considered:** leaving zeros as real demand (biased low), or labeling them stockouts (claims
  something the data can't show).

## 2026-11-28 · Big Box days without a price, and December 25, get no row

- **Decision:** in staging, no price that week means not on sale, so the day gets no row. Christmas
  is a closure.
- **Why:**
  - No day with sales lacks a price.
  - Pre-launch zeros (median 159 days per series) would otherwise look like zero demand.
  - On Christmas the whole chain sells almost nothing.

## 2026-11-28 · Keep the source's 6:00–22:00 stockout window

- **Decision:** `stockout_hours` = the source's `stock_hour6_22_cnt`, unchanged.
- **Why:**
  - Verified exact on all 4.85M rows.
  - Overnight stockouts are mostly an evening stockout waiting for the morning restock. They're
    already counted at 21:00, and fall in the lowest-demand hours.

## 2026-11-28 · Code uses customer names; dataset names only for provenance

- **Decision:** `freshmart` and `bigbox` in S3 paths, assets, tables and views. FreshRetailNet and
  M5 appear only in provenance fields and download folders.
- **Why:** keeps the "two customers sent us files" model consistent and stops dataset acronyms from
  leaking into pipeline code.

## 2026-11-27 · `customer_id` is a permanent text slug

- **Decision:** `freshmart` and `bigbox`, enforced by a foreign key to `dim_customer`.
- **Why:**
  - Readable in paths, partition keys, URLs and logs.
  - Adding a customer is a row insert.
- **Considered:** integer ids, which suit systems with many customers created on the fly.

## 2026-11-27 · One canonical model; customer differences in staging and configuration

- **Decision:**
  - Customer-specific logic lives only in staging.
  - Per-customer behavior comes from `dim_customer` (stockout data, safety buffer, unit label,
    promo skipping).
  - Everything after staging is one shared code path.
- **Why:** the onboarding story is "two customers, two file shapes, one model". Forking logic per
  customer would not scale to a third customer.

## 2026-11-27 · Deterministic forecast and recommendation; the LLM only explains

- **Decision:**
  - The forecast averages the same weekday over 4 weeks, skipping censored days. A trend
    adjustment was added on 2026-11-28 (see above).
  - The order quantity is the forecast plus a safety buffer.
  - The LLM writes summaries from a precomputed fact sheet.
- **Why:** testable, free, and explainable.
  - Backtested on Fresh Mart's eval week (all 50,000 series, one 7-day forecast): 39.6% WAPE.
    Skipping heavy-stockout days cuts under-forecast bias from 14% to 10% on uncensored days.
    The 2026-11-28 trend backtest used a different sample (5,000 series, 6 weekly starting
    points), so its 34.5% baseline isn't comparable with this 39.6%.
  - LLMs do arithmetic unreliably, and the same input could give different numbers.
- **Considered:** an LLM producing the order quantity directly.

## 2026-11-27 · Recommendations are not keyed by window

- **Decision:** the 7/14/28-day window changes the chart, fact sheet and summary, not the order
  quantity, which always covers the next 7 days.

## 2026-11-27 · Chat through MCP, not on the page

- **Decision:** cross-item questions go through the read-only MCP server and the visitor's own
  Claude. The page adds a store overview listing items that need action.
- **Why:** a chat box on the page means paying for every conversation and defending against abuse.
  With MCP, the visitor's Claude pays.

## 2026-11-24 · Two public datasets as two mock customers

- **Decision:** FreshRetailNet-50K as Fresh Mart and M5 as Big Box.
- **Why:**
  - Two genuinely different file shapes.
  - FreshRetailNet's hourly stockout flags show censored demand directly.
  - M5 brings scale: 59M rows unpivoted.
- **Handling:**
  - Raw data stays in gitignored `data/`.
  - M5 is non-commercial: only a curated, derived excerpt is published.
  - FreshRetailNet is CC BY 4.0, so it's credited.
