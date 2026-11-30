import datetime
import re

import pytest

from salsa.models import (
    CustomerId,
    DimCustomer,
    DimProduct,
    DimStore,
    OrderRecommendation,
    Summary,
)
from salsa.service import _stub_data
from salsa.service.queries import (
    NotFoundError,
    SalesSeries,
    StoreOverviewRow,
    get_recommendation,
    get_series,
    get_store_overview,
    get_summary,
    list_customers,
    list_products,
    list_stores,
)


def _first_series(customer: CustomerId) -> tuple[str, str]:
    store = list_stores(customer)[0].store_id
    return store, list_products(customer, store)[0].product_id


def _unit_label(customer: CustomerId) -> str:
    return next(c.unit_label for c in list_customers() if c.customer_id == customer)


def test_list_customers_returns_every_customer() -> None:
    customers = list_customers()
    assert all(isinstance(c, DimCustomer) for c in customers)
    assert {c.customer_id for c in customers} == set(CustomerId)


@pytest.mark.parametrize("customer", list(CustomerId))
def test_list_stores_and_products_return_the_customers_rows(customer: CustomerId) -> None:
    stores = list_stores(customer)
    assert stores
    assert all(isinstance(s, DimStore) and s.customer_id == customer for s in stores)
    products = list_products(customer, stores[0].store_id)
    assert products
    assert all(isinstance(p, DimProduct) and p.customer_id == customer for p in products)
    assert not any(p.is_giveaway for p in products)


@pytest.mark.parametrize("customer", list(CustomerId))
def test_get_series_returns_actuals_and_forecast_within_the_range(customer: CustomerId) -> None:
    store, product = _first_series(customer)
    as_of = get_recommendation(customer, store, product).as_of_date
    start = as_of - datetime.timedelta(days=6)
    end = as_of + datetime.timedelta(days=7)

    series = get_series(customer, store=store, product=product, start=start, end=end)

    assert isinstance(series, SalesSeries)
    assert series.unit_label == _unit_label(customer)
    assert [row.date for row in series.actuals] == [
        start + datetime.timedelta(days=day) for day in range(7)
    ]
    assert [row.target_date for row in series.forecast] == [
        as_of + datetime.timedelta(days=day) for day in range(1, 8)
    ]


def test_get_series_rejects_start_after_end() -> None:
    store, product = _first_series(CustomerId.FRESHMART)
    day = datetime.date(2024, 7, 1)
    with pytest.raises(ValueError, match="after end"):
        get_series(
            CustomerId.FRESHMART,
            store=store,
            product=product,
            start=day,
            end=day - datetime.timedelta(days=1),
        )


@pytest.mark.parametrize("customer", list(CustomerId))
def test_get_recommendation_and_summary_match(customer: CustomerId) -> None:
    store, product = _first_series(customer)
    recommendation = get_recommendation(customer, store, product)
    assert isinstance(recommendation, OrderRecommendation)
    for window_days in (7, 14, 28):
        summary = get_summary(customer, store, product, window_days)
        assert isinstance(summary, Summary)
        assert summary.window_days == window_days
        assert summary.summary.action == recommendation.action
        assert summary.summary.quantity == recommendation.order_qty


def test_get_summary_rejects_a_window_outside_the_allowed_ones() -> None:
    store, product = _first_series(CustomerId.BIGBOX)
    with pytest.raises(ValueError, match=re.escape("one of (7, 14, 28), got 30")):
        get_summary(CustomerId.BIGBOX, store, product, 30)  # type: ignore[arg-type]


def test_a_known_series_without_rows_raises_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    store, product = _first_series(CustomerId.FRESHMART)
    monkeypatch.setattr(_stub_data, "SUMMARIES", ())
    monkeypatch.setattr(_stub_data, "RECOMMENDATIONS", ())
    with pytest.raises(NotFoundError, match="No 7-day summary"):
        get_summary(CustomerId.FRESHMART, store, product, 7)
    with pytest.raises(NotFoundError, match="No order recommendation"):
        get_recommendation(CustomerId.FRESHMART, store, product)


def test_unknown_store_names_the_function_to_call_first() -> None:
    message = "Unknown store 99 for freshmart. Call list_stores first."
    with pytest.raises(NotFoundError, match=re.escape(message)):
        list_products(CustomerId.FRESHMART, "99")
    with pytest.raises(NotFoundError, match=re.escape(message)):
        get_store_overview(CustomerId.FRESHMART, "99", limit=5)
    with pytest.raises(NotFoundError, match=re.escape(message)):
        get_recommendation(CustomerId.FRESHMART, "99", "117")


def test_unknown_product_names_the_function_to_call_first() -> None:
    store = list_stores(CustomerId.BIGBOX)[0].store_id
    message = f"Unknown product FOODS_9_999 at bigbox store {store}. Call list_products first."
    with pytest.raises(NotFoundError, match=re.escape(message)):
        get_recommendation(CustomerId.BIGBOX, store, "FOODS_9_999")
    with pytest.raises(NotFoundError, match=re.escape(message)):
        get_summary(CustomerId.BIGBOX, store, "FOODS_9_999", 7)
    with pytest.raises(NotFoundError, match=re.escape(message)):
        get_series(
            CustomerId.BIGBOX,
            store=store,
            product="FOODS_9_999",
            start=datetime.date(2016, 5, 1),
            end=datetime.date(2016, 5, 22),
        )


@pytest.mark.parametrize(
    ("customer", "expected_order"),
    [
        (CustomerId.FRESHMART, ["70", "117", "4"]),
        (CustomerId.BIGBOX, ["FOODS_3_586", "FOODS_3_252", "FOODS_3_090"]),
    ],
)
def test_store_overview_ranks_actions_first_by_relative_move(
    customer: CustomerId, expected_order: list[str]
) -> None:
    store = list_stores(customer)[0].store_id
    rows = get_store_overview(customer, store, limit=100)

    assert all(isinstance(row, StoreOverviewRow) for row in rows)
    assert all(row.unit_label == _unit_label(customer) for row in rows)
    assert [row.product_id for row in rows] == expected_order


def test_store_overview_limit_caps_the_rows() -> None:
    store = list_stores(CustomerId.FRESHMART)[0].store_id
    full = get_store_overview(CustomerId.FRESHMART, store, limit=100)
    assert len(full) > 1
    assert get_store_overview(CustomerId.FRESHMART, store, limit=1) == full[:1]


def test_store_overview_rejects_a_limit_below_one() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        get_store_overview(CustomerId.FRESHMART, "99", limit=0)
