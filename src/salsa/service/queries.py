"""Read functions the API and the MCP server call, and the result types that aren't tables.

The functions currently read the hard-coded rows in `salsa.service._stub_data`.
"""

import datetime
import math
from operator import attrgetter
from typing import get_args

from pydantic import BaseModel

from salsa.models import (
    Action,
    CustomerId,
    DimCustomer,
    DimProduct,
    DimStore,
    FactSalesDaily,
    ForecastDaily,
    OrderRecommendation,
    Summary,
    WindowDays,
)
from salsa.service import _stub_data

OVERVIEW_WINDOW_DAYS: WindowDays = 7
ALLOWED_WINDOW_DAYS: tuple[int, ...] = get_args(WindowDays)


class NotFoundError(Exception):
    """An id or row the caller asked for doesn't exist.

    For an unknown id, the message names the function to call first.
    """


class SalesSeries(BaseModel):
    """Daily actuals and forecast days for one store-product pair, oldest first.

    `unit_label` names the unit of `units` and `forecast_units`.
    """

    unit_label: str
    actuals: list[FactSalesDaily]
    forecast: list[ForecastDaily]


class StoreOverviewRow(BaseModel):
    """One product in a store overview: its latest recommendation and 7-day summary headline.

    `unit_label` names the unit of `order_qty`.
    """

    product_id: str
    action: Action
    order_qty: float
    unit_label: str
    headline: str


def list_customers() -> list[DimCustomer]:
    """All customers, by id."""
    return sorted(_stub_data.CUSTOMERS, key=attrgetter("customer_id"))


def list_stores(customer: CustomerId) -> list[DimStore]:
    """The customer's stores that have curated series, by id."""
    store_ids = {s.store_id for s in _stub_data.CURATED_SERIES if s.customer_id == customer}
    stores = [s for s in _stub_data.STORES if s.customer_id == customer and s.store_id in store_ids]
    return sorted(stores, key=attrgetter("store_id"))


def list_products(customer: CustomerId, store: str) -> list[DimProduct]:
    """The curated products at one store, by id.

    Raises `NotFoundError` if the store is unknown.
    """
    _check_store(customer, store)
    product_ids = {
        s.product_id
        for s in _stub_data.CURATED_SERIES
        if s.customer_id == customer and s.store_id == store
    }
    products = [
        p for p in _stub_data.PRODUCTS if p.customer_id == customer and p.product_id in product_ids
    ]
    return sorted(products, key=attrgetter("product_id"))


def get_series(
    customer: CustomerId,
    *,
    store: str,
    product: str,
    start: datetime.date,
    end: datetime.date,
) -> SalesSeries:
    """Daily sales and the latest forecast's days that fall between `start` and `end`, inclusive.

    Raises `NotFoundError` if the store or product is unknown, and `ValueError` if `start` is
    after `end`.
    """
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    _check_series(customer, store, product)
    actuals = [
        row
        for row in _stub_data.SALES
        if _is_series(row, customer, store, product) and start <= row.date <= end
    ]
    forecasts = [row for row in _stub_data.FORECASTS if _is_series(row, customer, store, product)]
    if not forecasts:
        raise NotFoundError(f"No forecast for product {product} at {customer} store {store}.")
    latest_as_of = max(row.as_of_date for row in forecasts)
    forecast = [
        row
        for row in forecasts
        if row.as_of_date == latest_as_of and start <= row.target_date <= end
    ]
    return SalesSeries(
        unit_label=_unit_label(customer),
        actuals=sorted(actuals, key=attrgetter("date")),
        forecast=sorted(forecast, key=attrgetter("target_date")),
    )


def get_recommendation(customer: CustomerId, store: str, product: str) -> OrderRecommendation:
    """The latest order recommendation for one store-product pair.

    Raises `NotFoundError` if the store or product is unknown or has no recommendation.
    """
    _check_series(customer, store, product)
    return _latest_recommendation(customer, store, product)


def get_summary(customer: CustomerId, store: str, product: str, window_days: WindowDays) -> Summary:
    """The latest summary for one store-product pair and window.

    Raises `NotFoundError` if the store or product is unknown or has no summary for the window,
    and `ValueError` if `window_days` isn't one of `ALLOWED_WINDOW_DAYS`.
    """
    if window_days not in ALLOWED_WINDOW_DAYS:
        raise ValueError(f"window_days must be one of {ALLOWED_WINDOW_DAYS}, got {window_days}")
    _check_series(customer, store, product)
    return _latest_summary(customer, store, product, window_days)


def get_store_overview(customer: CustomerId, store: str, limit: int) -> list[StoreOverviewRow]:
    """Up to `limit` products at one store, the ones that most need attention first.

    Products whose action isn't hold come first. Within each group, products are ordered by how
    far `order_qty` moves from `last_7d_units`, relative to `last_7d_units`, largest first, then
    by product id. The headline comes from the 7-day summary.

    Raises `NotFoundError` if the store is unknown, and `ValueError` if `limit` is below 1.
    """
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    recommendations = [
        _latest_recommendation(customer, store, product.product_id)
        for product in list_products(customer, store)
    ]
    unit_label = _unit_label(customer)
    ranked = sorted(
        recommendations,
        key=lambda rec: (rec.action == Action.HOLD, -_relative_move(rec), rec.product_id),
    )
    return [
        StoreOverviewRow(
            product_id=rec.product_id,
            action=rec.action,
            order_qty=rec.order_qty,
            unit_label=unit_label,
            headline=_latest_summary(
                customer, store, rec.product_id, OVERVIEW_WINDOW_DAYS
            ).summary.headline,
        )
        for rec in ranked[:limit]
    ]


def _check_store(customer: CustomerId, store: str) -> None:
    if not any(s.store_id == store for s in list_stores(customer)):
        raise NotFoundError(f"Unknown store {store} for {customer}. Call list_stores first.")


def _unit_label(customer: CustomerId) -> str:
    return next(c.unit_label for c in _stub_data.CUSTOMERS if c.customer_id == customer)


def _check_series(customer: CustomerId, store: str, product: str) -> None:
    if not any(p.product_id == product for p in list_products(customer, store)):
        raise NotFoundError(
            f"Unknown product {product} at {customer} store {store}. Call list_products first."
        )


def _is_series(
    row: FactSalesDaily | ForecastDaily | OrderRecommendation | Summary,
    customer: CustomerId,
    store: str,
    product: str,
) -> bool:
    return row.customer_id == customer and row.store_id == store and row.product_id == product


def _latest_recommendation(customer: CustomerId, store: str, product: str) -> OrderRecommendation:
    rows = [row for row in _stub_data.RECOMMENDATIONS if _is_series(row, customer, store, product)]
    if not rows:
        raise NotFoundError(
            f"No order recommendation for product {product} at {customer} store {store}."
        )
    return max(rows, key=attrgetter("as_of_date"))


def _latest_summary(
    customer: CustomerId, store: str, product: str, window_days: WindowDays
) -> Summary:
    rows = [
        row
        for row in _stub_data.SUMMARIES
        if _is_series(row, customer, store, product) and row.window_days == window_days
    ]
    if not rows:
        raise NotFoundError(
            f"No {window_days}-day summary for product {product} at {customer} store {store}."
        )
    return max(rows, key=attrgetter("as_of_date"))


def _relative_move(rec: OrderRecommendation) -> float:
    if rec.last_7d_units == 0:
        return math.inf if rec.order_qty > 0 else 0.0
    return abs(rec.order_qty - rec.last_7d_units) / rec.last_7d_units
