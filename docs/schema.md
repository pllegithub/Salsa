# Data contract

The canonical model that both customers' data is mapped into, and the serving tables the API and
MCP server read. This document is the source of truth: change it here first, then the code.

Status: **draft**. Items marked *(open)* are not decided yet.

## Customers

| `customer_id` | Name | Source dataset | Delivered as |
|---|---|---|---|
| `freshmart` | Fresh Mart | [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) (CC BY 4.0) | Parquet: one row per store, product and day, with 24-hour arrays for sales and stock status |
| `bigbox` | Big Box | [M5 Forecasting](https://www.kaggle.com/competitions/m5-forecasting-accuracy) (Walmart) | Wide CSV (one column per day) + calendar + weekly prices |

## Layers

```
raw files → staging (one per customer) → canonical (dims + fact) → marts → summaries → serving (Postgres)
```

- **Staging** is the only place with customer-specific logic: unpivoting, renaming, cleaning.
- **Canonical** and everything after it is one shared code path for all customers.
- **Serving** tables hold only the curated subset (see `curated_series`).

Diagrams of the data flow and service architecture are in [docs/architecture.md](architecture.md).

The Postgres DDL for every table below is
[`src/salsa/models/schema.sql`](../src/salsa/models/schema.sql), and the matching Pydantic models
are in [`src/salsa/models/`](../src/salsa/models/). A test checks that the two have the same
columns.

## Conventions

- **Keys:** every table's key starts with `customer_id`. Store and product ids are `text`, because
  one customer uses integers (`235`) and the other codes (`CA_1`).
- **`customer_id` is a permanent slug** (`freshmart`, `bigbox`): it appears in S3 paths,
  partition keys, URLs and cache keys, so it never changes. Rename a customer through
  `dim_customer.display_name` instead.
  - Postgres: every table references `dim_customer` with a foreign key, not an enum type, so adding
    a customer is a row insert.
  - Python: a `StrEnum`.
- **Nulls:** a column a customer cannot supply is `null`, never a placeholder like `0` or `-1`.
- **Missing rows vs zero:** a `fact_sales_daily` row means the product was listed that day.
  - `units = 0` means it was listed but nothing sold.
  - No row means it wasn't listed (for example, no price that week) or the store was closed.
- **Units:** `units` is in each customer's own unit, named by `dim_customer.unit_label`. Fresh Mart's
  values are relative units (multiplied by an undisclosed constant), not item counts.
- **Dates:** `date` is the real date in the customer's own data. Customers are not shifted onto a
  shared calendar, so each has its own latest `as_of_date` (Fresh Mart in 2024, Big Box in 2016).
- **Naming:** `snake_case`; booleans start with `is_` or `has_`.
  - **Code names things after the customer, not the source dataset.** Use `freshmart` and `bigbox`
    in S3 paths, Dagster assets, tables, views and tests.
  - Pipeline assets follow `<layer>_<customer>__<entity>`, for example `raw_bigbox__sales_wide`,
    `stg_bigbox__calendar` and `stg_freshmart__sales`. Shared layers drop the customer:
    `fact_sales_daily`, `dim_store`.
  - **Dataset names appear only as provenance:** `dim_customer.source_dataset`, attribution text,
    and the local download folders in `data/raw/` (`freshretailnet/`, `m5/`).

---

## Canonical tables

### `dim_customer`

One row per customer. Per-customer behavior is driven from here, not hard-coded.

| Column | Type | Null | Description |
|---|---|---|---|
| `customer_id` | text | no | **PK.** `freshmart` or `bigbox` |
| `display_name` | text | no | Name shown on the page |
| `source_dataset` | text | no | Dataset the data comes from |
| `unit_label` | text | no | `relative units` (Fresh Mart) or `units` (Big Box) |
| `has_stockout_data` | boolean | no | Whether `stockout_hours` is populated. Turns on stockout-aware forecasting and stockout mentions in summaries |
| `service_level_z` | numeric(4,2) | no | Safety-buffer multiplier for recommendations. Fresh Mart `1.00` (covers the week about 84% of the time; perishables), Big Box `1.65` (about 95%; shelf-stable) |
| `skip_promo_days` | boolean | no | Whether forecast history skips promo days. True for Big Box (promos are rare); false for Fresh Mart (44% of its days are promo days) |
| `attribution` | text | yes | Credit text required by the source license |

### `dim_store`

| Column | Type | Null | Description | Fresh Mart | Big Box |
|---|---|---|---|---|---|
| `customer_id` | text | no | **PK** | `freshmart` | `bigbox` |
| `store_id` | text | no | **PK** | `store_id` (integer as text; a front warehouse for online orders) | `store_id` (`CA_1`) |
| `region` | text | no | Location group | `city_id` (e.g. `city_0`) | `state_id` (`CA`, `TX`, `WI`) |

### `dim_product`

| Column | Type | Null | Description | Fresh Mart | Big Box |
|---|---|---|---|---|---|
| `customer_id` | text | no | **PK** | `freshmart` | `bigbox` |
| `product_id` | text | no | **PK** | `product_id` (integer as text) | `item_id` (`FOODS_3_090`) |
| `category` | text | no | Top category level | `management_group_id` | `cat_id` (`FOODS`) |
| `category_path` | text | no | Full path, broadest first, joined with ` › ` | management group › first › second › third category | `cat_id › dept_id` |
| `is_giveaway` | boolean | no | Handed out free rather than sold: 100% off on at least 90% of its days. Kept in the pipeline, never served | true for products 267 and 589 | false |

### `fact_sales_daily`

One row per customer, store, product and listed day.

| Column | Type | Null | Description | Fresh Mart | Big Box |
|---|---|---|---|---|---|
| `customer_id` | text | no | **PK** | | |
| `store_id` | text | no | **PK** | `store_id` | `store_id` |
| `product_id` | text | no | **PK** | `product_id` | `item_id` |
| `date` | date | no | **PK.** Real date in the customer's data | `dt` | calendar `date` via `d` |
| `units` | numeric(12,2) | no | Units sold, in `unit_label` | `sale_amount` (= sum of `hours_sale`) | `d_N` value after unpivot |
| `stockout_hours` | smallint | yes | Out-of-stock hours between 6:00 and 22:00, 0 to 16 | `stock_hour6_22_cnt` | null |
| `price` | numeric(10,2) | yes | Selling price that day | null | `sell_price` for the date's week |
| `discount_rate` | numeric(4,3) | yes | Fraction off the regular price: `0.10` = 10% off, `0` = none | `1 - discount` | null |
| `event_name` | text | yes | Holiday or event on `date`, null otherwise. Context for summaries; not used in the forecast | Name from a small lookup of the public holidays in its window | `event_name_1` (plus `event_name_2` when present) |
| `is_promo` | boolean | yes | Item on a temporary promotion. Null when it can't be determined yet | `discount_rate >= 0.05` | True for every day of a temporary price cut: from the week the price falls at least 10% below the previous week's, until the week it returns to within 2% of that pre-cut price, if that happens within 4 weeks. False if it doesn't (a permanent markdown). Null while a cut is open and its 4 weeks haven't passed |
| `is_unexplained_zero` | boolean | yes | Zero sales on a day the item's recent rate makes a zero very unlikely: a probable empty shelf the customer didn't report. Set only for customers without stockout data | null | Derived: see the Big Box notes |

### Customer-specific rules

Which rows exist, how values are cleaned, and what the data can't tell us are documented per
customer, with the observations behind each rule:

- [Fresh Mart](customers/freshmart.md)
- [Big Box](customers/bigbox.md)

Decisions and their reasons are logged in [docs/decisions.md](decisions.md).

### `curated_series`

The store-product pairs that get forecasts, summaries and a place on the page. The pipeline
processes everything; only these pairs are served.

| Column | Type | Null | Description |
|---|---|---|---|
| `customer_id` | text | no | **PK** |
| `store_id` | text | no | **PK** |
| `product_id` | text | no | **PK** |
| `reason` | text | no | Why it's included: `top_seller`, `heavy_stockouts`, `eval_case`, … |

Selection, about 20 products per store and about 260 series in total. Giveaway products are never
included.

- **Fresh Mart: the 10 busiest stores** by total sales (all in city 0). Per store:
  1. the products all 10 stores carry: 10 at profiling time (117, 70, 215, 4, 486, 122, 118, 596,
     834, 783), which allows cross-store comparisons;
  2. the store's own top sellers, up to about 20 products;
  3. deliberate eval cases from these stores (heavy stockouts, promo spike, declining, sparse
     data), replacing top sellers where needed.
- **Big Box: one store per state,** `CA_3`, `TX_2` and `WI_2` (the most high-volume FOODS items in
  each state). The same 20 FOODS items in all three: the top sellers among the 67 items that
  average at least 5 units a day in all three stores over the last 90 days.

---

## Serving tables (Postgres)

Written by the pipeline with the write role; read through `service/` with the read-only role.
Every table also carries `customer_id`, `store_id` and `product_id` (or `customer_id` alone where
noted) as the leading key columns: `text`, not null, part of the primary key, and referencing
`curated_series` (or `dim_customer`).

Postgres also holds the canonical tables above, with `fact_sales_daily` limited to the curated
series: the page's chart reads it.

### `forecast_daily`

The forecast for each day is the same-weekday average, adjusted by half the recent trend:

```
base      = average units on the same weekday over the prior 4 weeks
trend     = average units over the last 7 days ÷ average units over the last 28 days
            (clipped to 0.5–2; 1 when there's no history or the 28-day average is 0)
forecast  = base × (1 + 0.5 × (trend − 1))
```

Every average skips these days:
- days with `stockout_hours >= 8`;
- days where `is_unexplained_zero` is true;
- promo days, when `dim_customer.skip_promo_days` is true. A null `is_promo` (a recent price cut
  whose outcome isn't known yet) counts as a promo day: a promotion left in would inflate the
  average, while a markdown skipped by mistake only costs a few weeks of history.

If no days remain, it falls back to all days. Last year's sales are not used: in backtests they
made item-level forecasts worse.

| Column | Type | Null | Description |
|---|---|---|---|
| `as_of_date` | date | no | **PK.** Last day of history the forecast used |
| `target_date` | date | no | **PK.** Day being forecast (`as_of_date` + 1 to + 7) |
| `forecast_units` | numeric(12,2) | no | Expected units |
| `method` | text | no | e.g. `same_weekday_4wk_damped_trend` |

### `order_recommendation`

Not keyed by window: the window changes what the page shows, not the order.

| Column | Type | Null | Description |
|---|---|---|---|
| `as_of_date` | date | no | **PK** |
| `horizon_days` | smallint | no | Days the order covers (7) |
| `forecast_total` | numeric(12,2) | no | Sum of `forecast_daily` over the horizon |
| `safety_buffer` | numeric(12,2) | no | `service_level_z × std dev of daily units × √horizon_days` |
| `order_qty` | numeric(12,2) | no | `forecast_total + safety_buffer`, summed after both are rounded to 2 decimals |
| `last_7d_units` | numeric(12,2) | no | Units sold in the 7 days up to `as_of_date` |
| `action` | text | no | `increase` if `order_qty` is more than 10% above `last_7d_units`, `decrease` if more than 10% below, otherwise `hold`. The ±10% is a default pending investigation |

Neither customer reports inventory on hand, so `order_qty` is the demand to cover, not units to buy.

### `fact_sheet`

The only input the LLM sees. Built deterministically from the tables above.

| Column | Type | Null | Description |
|---|---|---|---|
| `as_of_date` | date | no | **PK** |
| `window_days` | smallint | no | **PK.** `7`, `14` or `28` |
| `facts` | jsonb | no | Window vs prior window, peak weekday, stockout share (if `has_stockout_data`), unexplained zero days (if not), promo days and the item's own promo lift, events in the window and the forecast week, forecast, recommendation, data-quality flags |
| `facts_hash` | text | no | Hash of `facts`, used in the summary cache key |

### `summary`

| Column | Type | Null | Description |
|---|---|---|---|
| `as_of_date` | date | no | **PK** |
| `window_days` | smallint | no | **PK** |
| `summary` | jsonb | no | Headline (≤ 15 words), 2–3 drivers with `fact_refs`, action + quantity, caveats, confidence |
| `cache_key` | text | no | Hash of `facts_hash` + `prompt_version` + model id. Unchanged inputs are never regenerated; a new prompt or model regenerates everything |
| `prompt_version` | text | no | e.g. `v2` |
| `model` | text | no | Model id that wrote it; `template` for fallbacks |
| `is_fallback` | boolean | no | True when the LLM output failed a check and a template was stored instead |
| `created_at` | timestamptz | no | |

The `summary` JSON object:

| Field | Type | Description |
|---|---|---|
| `headline` | string | 15 words or fewer |
| `drivers` | array of 2–3 objects | Each has `text` (string) and `fact_refs` (at least one key into the fact sheet's `facts`) |
| `action` | string | `increase`, `hold` or `decrease`, as in `order_recommendation` |
| `quantity` | number | `order_qty` from `order_recommendation`, in `unit_label` |
| `caveats` | array of strings | Data-quality and context warnings; may be empty |
| `confidence` | string | `low`, `medium` or `high` |

### `backtest_metrics`

Keyed by `customer_id` only, not store or product.

| Column | Type | Null | Description |
|---|---|---|---|
| `customer_id` | text | no | **PK** |
| `method` | text | no | **PK.** Forecast method scored |
| `as_of_date` | date | no | **PK.** Last day of history used |
| `scope` | text | no | **PK.** `all_days` or `uncensored_days`: actual days the forecast wouldn't treat as censored, so neither `stockout_hours >= 8` nor `is_unexplained_zero` true. A null in either column counts as not censored, so each customer is filtered on the column it has |
| `horizon_days` | smallint | no | Days forecast and scored |
| `wape` | numeric(10,4) | no | Total absolute error ÷ total actual units |
| `bias` | numeric(10,4) | no | Total (forecast − actual) ÷ total actual. Negative = under-forecast |
| `days_scored` | integer | no | Store-product-days in the score |

---

## Checks

Enforced as Dagster asset checks on every partition:

| Table | Check |
|---|---|
| all | No duplicate primary keys |
| `fact_sales_daily` | `units >= 0` |
| `fact_sales_daily` | `stockout_hours` between 0 and 16, and null exactly when `has_stockout_data` is false |
| `fact_sales_daily` | `discount_rate` between 0 and 1 |
| `fact_sales_daily` | `is_unexplained_zero` is null exactly when `has_stockout_data` is true, and true only where `units = 0` |
| `fact_sales_daily` | At least one row per customer-date partition |
| `curated_series` | No product with `is_giveaway` = true |
| `order_recommendation` | `order_qty = forecast_total + safety_buffer`, and `safety_buffer >= 0`. The pipeline rounds `forecast_total` and `safety_buffer` to 2 decimals first and stores their sum as `order_qty`, so the check holds exactly |
| `summary` | Quantity equals the stored `order_qty` and action matches `order_recommendation`; every number appears in the fact sheet |

## Data handling

- Raw files never enter the repository; they live in gitignored `data/` locally and in S3.
- **Big Box (M5)** is licensed for non-commercial, academic use. Only derived tables for the
  curated subset are published.
- **Fresh Mart (FreshRetailNet-50K)** requires attribution wherever its data is shown. The text
  is in `dim_customer.attribution`.
