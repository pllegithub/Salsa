"""Pydantic models for the canonical and serving tables in `docs/schema.md`.

Each table model has the same fields, in the same order, as its table in `schema.sql`.
"""

import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

HEADLINE_MAX_WORDS = 15

WindowDays = Literal[7, 14, 28]


class CustomerId(StrEnum):
    FRESHMART = "freshmart"
    BIGBOX = "bigbox"


class Action(StrEnum):
    INCREASE = "increase"
    HOLD = "hold"
    DECREASE = "decrease"


class BacktestScope(StrEnum):
    ALL_DAYS = "all_days"
    UNCENSORED_DAYS = "uncensored_days"


class Confidence(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# Canonical tables


class DimCustomer(BaseModel):
    customer_id: CustomerId
    display_name: str
    source_dataset: str
    unit_label: str
    has_stockout_data: bool
    service_level_z: float
    skip_promo_days: bool
    attribution: str | None


class DimStore(BaseModel):
    customer_id: CustomerId
    store_id: str
    region: str


class DimProduct(BaseModel):
    customer_id: CustomerId
    product_id: str
    category: str
    category_path: str
    is_giveaway: bool


class CuratedSeries(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    reason: str


class FactSalesDaily(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    date: datetime.date
    units: float = Field(ge=0)
    stockout_hours: int | None = Field(ge=0, le=16)
    price: float | None
    discount_rate: float | None = Field(ge=0, le=1)
    event_name: str | None
    is_promo: bool | None
    is_unexplained_zero: bool | None


# Serving tables


class ForecastDaily(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    as_of_date: datetime.date
    target_date: datetime.date
    forecast_units: float
    method: str


class OrderRecommendation(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    as_of_date: datetime.date
    horizon_days: int
    forecast_total: float
    safety_buffer: float = Field(ge=0)
    order_qty: float
    last_7d_units: float
    action: Action


class FactSheet(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    as_of_date: datetime.date
    window_days: WindowDays
    facts: dict[str, Any]
    facts_hash: str


class Driver(BaseModel):
    """One driver in a summary, with the fact sheet keys it cites."""

    model_config = ConfigDict(extra="forbid")

    text: str
    fact_refs: list[str] = Field(min_length=1)


class SummaryContent(BaseModel):
    """The JSON object stored in `summary.summary`."""

    model_config = ConfigDict(extra="forbid")

    headline: str
    drivers: list[Driver] = Field(min_length=2, max_length=3)
    action: Action
    quantity: float
    caveats: list[str]
    confidence: Confidence

    @field_validator("headline")
    @classmethod
    def _check_headline_length(cls, headline: str) -> str:
        word_count = len(headline.split())
        if word_count == 0 or word_count > HEADLINE_MAX_WORDS:
            raise ValueError(
                f"headline must have 1 to {HEADLINE_MAX_WORDS} words, got {word_count}"
            )
        return headline


class Summary(BaseModel):
    customer_id: CustomerId
    store_id: str
    product_id: str
    as_of_date: datetime.date
    window_days: WindowDays
    summary: SummaryContent
    cache_key: str
    prompt_version: str
    model: str
    is_fallback: bool
    created_at: AwareDatetime


class BacktestMetrics(BaseModel):
    customer_id: CustomerId
    method: str
    as_of_date: datetime.date
    scope: BacktestScope
    horizon_days: int
    wape: float
    bias: float
    days_scored: int
