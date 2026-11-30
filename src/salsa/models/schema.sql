-- Postgres 15+ DDL for the canonical and serving tables in docs/schema.md.
-- Creates only missing tables: an existing table is left as is, so a changed table must be
-- dropped and recreated (or migrated).

-- Canonical tables

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id       text         NOT NULL,
    display_name      text         NOT NULL,
    source_dataset    text         NOT NULL,
    unit_label        text         NOT NULL,
    has_stockout_data boolean      NOT NULL,
    service_level_z   numeric(4,2) NOT NULL,
    skip_promo_days   boolean      NOT NULL,
    attribution       text,
    PRIMARY KEY (customer_id)
);

CREATE TABLE IF NOT EXISTS dim_store (
    customer_id text NOT NULL REFERENCES dim_customer (customer_id),
    store_id    text NOT NULL,
    region      text NOT NULL,
    PRIMARY KEY (customer_id, store_id)
);

CREATE TABLE IF NOT EXISTS dim_product (
    customer_id   text    NOT NULL REFERENCES dim_customer (customer_id),
    product_id    text    NOT NULL,
    category      text    NOT NULL,
    category_path text    NOT NULL,
    is_giveaway   boolean NOT NULL,
    PRIMARY KEY (customer_id, product_id)
);

CREATE TABLE IF NOT EXISTS curated_series (
    customer_id text NOT NULL REFERENCES dim_customer (customer_id),
    store_id    text NOT NULL,
    product_id  text NOT NULL,
    reason      text NOT NULL,
    PRIMARY KEY (customer_id, store_id, product_id),
    FOREIGN KEY (customer_id, store_id) REFERENCES dim_store (customer_id, store_id),
    FOREIGN KEY (customer_id, product_id) REFERENCES dim_product (customer_id, product_id)
);

-- Holds only the curated series.
CREATE TABLE IF NOT EXISTS fact_sales_daily (
    customer_id         text          NOT NULL REFERENCES dim_customer (customer_id),
    store_id            text          NOT NULL,
    product_id          text          NOT NULL,
    date                date          NOT NULL,
    units               numeric(12,2) NOT NULL CHECK (units >= 0),
    stockout_hours      smallint      CHECK (stockout_hours BETWEEN 0 AND 16),
    price               numeric(10,2),
    discount_rate       numeric(4,3)  CHECK (discount_rate BETWEEN 0 AND 1),
    event_name          text,
    is_promo            boolean,
    is_unexplained_zero boolean,
    PRIMARY KEY (customer_id, store_id, product_id, date),
    FOREIGN KEY (customer_id, store_id, product_id)
        REFERENCES curated_series (customer_id, store_id, product_id)
);

-- Serving tables

CREATE TABLE IF NOT EXISTS forecast_daily (
    customer_id    text          NOT NULL REFERENCES dim_customer (customer_id),
    store_id       text          NOT NULL,
    product_id     text          NOT NULL,
    as_of_date     date          NOT NULL,
    target_date    date          NOT NULL,
    forecast_units numeric(12,2) NOT NULL,
    method         text          NOT NULL,
    PRIMARY KEY (customer_id, store_id, product_id, as_of_date, target_date),
    FOREIGN KEY (customer_id, store_id, product_id)
        REFERENCES curated_series (customer_id, store_id, product_id)
);

CREATE TABLE IF NOT EXISTS order_recommendation (
    customer_id    text          NOT NULL REFERENCES dim_customer (customer_id),
    store_id       text          NOT NULL,
    product_id     text          NOT NULL,
    as_of_date     date          NOT NULL,
    horizon_days   smallint      NOT NULL,
    forecast_total numeric(12,2) NOT NULL,
    safety_buffer  numeric(12,2) NOT NULL CHECK (safety_buffer >= 0),
    order_qty      numeric(12,2) NOT NULL,
    last_7d_units  numeric(12,2) NOT NULL,
    action         text          NOT NULL CHECK (action IN ('increase', 'hold', 'decrease')),
    PRIMARY KEY (customer_id, store_id, product_id, as_of_date),
    FOREIGN KEY (customer_id, store_id, product_id)
        REFERENCES curated_series (customer_id, store_id, product_id)
);

CREATE TABLE IF NOT EXISTS fact_sheet (
    customer_id text     NOT NULL REFERENCES dim_customer (customer_id),
    store_id    text     NOT NULL,
    product_id  text     NOT NULL,
    as_of_date  date     NOT NULL,
    window_days smallint NOT NULL CHECK (window_days IN (7, 14, 28)),
    facts       jsonb    NOT NULL,
    facts_hash  text     NOT NULL,
    PRIMARY KEY (customer_id, store_id, product_id, as_of_date, window_days),
    FOREIGN KEY (customer_id, store_id, product_id)
        REFERENCES curated_series (customer_id, store_id, product_id)
);

CREATE TABLE IF NOT EXISTS summary (
    customer_id    text        NOT NULL REFERENCES dim_customer (customer_id),
    store_id       text        NOT NULL,
    product_id     text        NOT NULL,
    as_of_date     date        NOT NULL,
    window_days    smallint    NOT NULL CHECK (window_days IN (7, 14, 28)),
    summary        jsonb       NOT NULL,
    cache_key      text        NOT NULL,
    prompt_version text        NOT NULL,
    model          text        NOT NULL,
    is_fallback    boolean     NOT NULL,
    created_at     timestamptz NOT NULL,
    PRIMARY KEY (customer_id, store_id, product_id, as_of_date, window_days),
    FOREIGN KEY (customer_id, store_id, product_id)
        REFERENCES curated_series (customer_id, store_id, product_id)
);

CREATE TABLE IF NOT EXISTS backtest_metrics (
    customer_id  text          NOT NULL REFERENCES dim_customer (customer_id),
    method       text          NOT NULL,
    as_of_date   date          NOT NULL,
    scope        text          NOT NULL CHECK (scope IN ('all_days', 'uncensored_days')),
    horizon_days smallint      NOT NULL,
    wape         numeric(10,4) NOT NULL,
    bias         numeric(10,4) NOT NULL,
    days_scored  integer       NOT NULL,
    PRIMARY KEY (customer_id, method, as_of_date, scope)
);
