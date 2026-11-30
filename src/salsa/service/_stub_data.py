"""Hard-coded rows for the tables `salsa.service.queries` reads, one tuple per table.

One store per customer with three curated products each. Fresh Mart's history ends on
2024-07-02 and Big Box's on 2016-05-22; each series has 14 days of sales and a 7-day forecast.
"""

import datetime

from salsa.models import (
    Action,
    Confidence,
    CuratedSeries,
    CustomerId,
    DimCustomer,
    DimProduct,
    DimStore,
    Driver,
    FactSalesDaily,
    ForecastDaily,
    OrderRecommendation,
    Summary,
    SummaryContent,
    WindowDays,
)

FRESHMART_STORE = "235"
FRESHMART_AS_OF = datetime.date(2024, 7, 2)
BIGBOX_STORE = "CA_3"
BIGBOX_AS_OF = datetime.date(2016, 5, 22)
HISTORY_DAYS = 14
HORIZON_DAYS = 7
FORECAST_METHOD = "same_weekday_4wk_damped_trend"
SUMMARY_CREATED_AT = datetime.datetime(2026, 11, 29, 6, 0, tzinfo=datetime.UTC)
RELATIVE_UNITS_CAVEAT = "Units are relative, not item counts."
SHORT_HISTORY_CAVEAT = f"Only {HISTORY_DAYS} days of history are available, not 28."
DISCOUNT_CAVEAT = (
    "The forecast keeps the discount days. If the discount ends, demand may fall back toward "
    "the full-price week's 40.0 relative units."
)
ZERO_SALES_CAVEAT = "The zero-sales day is probably an empty shelf; the data can't confirm it."
PRICE_CUT_CAVEAT = "The cut is 2 days old: it may be a promotion or a permanent markdown."


def _freshmart_sales(
    product_id: str,
    units: tuple[float, ...],
    stockout_hours: tuple[int, ...],
    discount_rates: tuple[float, ...],
) -> list[FactSalesDaily]:
    first_date = FRESHMART_AS_OF - datetime.timedelta(days=HISTORY_DAYS - 1)
    return [
        FactSalesDaily(
            customer_id=CustomerId.FRESHMART,
            store_id=FRESHMART_STORE,
            product_id=product_id,
            date=first_date + datetime.timedelta(days=day),
            units=day_units,
            stockout_hours=hours,
            price=None,
            discount_rate=discount_rate,
            event_name=None,
            is_promo=discount_rate >= 0.05,
            is_unexplained_zero=None,
        )
        for day, (day_units, hours, discount_rate) in enumerate(
            zip(units, stockout_hours, discount_rates, strict=True)
        )
    ]


def _bigbox_sales(
    product_id: str,
    units: tuple[int, ...],
    prices: tuple[float, ...],
    is_promo: tuple[bool | None, ...],
) -> list[FactSalesDaily]:
    first_date = BIGBOX_AS_OF - datetime.timedelta(days=HISTORY_DAYS - 1)
    return [
        FactSalesDaily(
            customer_id=CustomerId.BIGBOX,
            store_id=BIGBOX_STORE,
            product_id=product_id,
            date=first_date + datetime.timedelta(days=day),
            units=day_units,
            stockout_hours=None,
            price=price,
            discount_rate=None,
            event_name=None,
            is_promo=day_is_promo,
            is_unexplained_zero=day_units == 0,
        )
        for day, (day_units, price, day_is_promo) in enumerate(
            zip(units, prices, is_promo, strict=True)
        )
    ]


def _forecasts(
    customer_id: CustomerId,
    *,
    store_id: str,
    product_id: str,
    as_of_date: datetime.date,
    units: tuple[float, ...],
) -> list[ForecastDaily]:
    return [
        ForecastDaily(
            customer_id=customer_id,
            store_id=store_id,
            product_id=product_id,
            as_of_date=as_of_date,
            target_date=as_of_date + datetime.timedelta(days=day),
            forecast_units=day_units,
            method=FORECAST_METHOD,
        )
        for day, day_units in enumerate(units, start=1)
    ]


def _recommendation(
    customer_id: CustomerId,
    *,
    store_id: str,
    product_id: str,
    as_of_date: datetime.date,
    forecast_total: float,
    safety_buffer: float,
    last_7d_units: float,
    action: Action,
) -> OrderRecommendation:
    return OrderRecommendation(
        customer_id=customer_id,
        store_id=store_id,
        product_id=product_id,
        as_of_date=as_of_date,
        horizon_days=HORIZON_DAYS,
        forecast_total=forecast_total,
        safety_buffer=safety_buffer,
        order_qty=round(forecast_total + safety_buffer, 2),
        last_7d_units=last_7d_units,
        action=action,
    )


def _summary(
    rec: OrderRecommendation,
    *,
    window_days: WindowDays,
    headline: str,
    drivers: list[tuple[str, list[str]]],
    caveats: list[str],
    confidence: Confidence,
) -> Summary:
    cache_key = f"stub:{rec.customer_id}:{rec.store_id}:{rec.product_id}:{window_days}"
    return Summary(
        customer_id=rec.customer_id,
        store_id=rec.store_id,
        product_id=rec.product_id,
        as_of_date=rec.as_of_date,
        window_days=window_days,
        summary=SummaryContent(
            headline=headline,
            drivers=[Driver(text=text, fact_refs=fact_refs) for text, fact_refs in drivers],
            action=rec.action,
            quantity=rec.order_qty,
            caveats=caveats,
            confidence=confidence,
        ),
        cache_key=cache_key,
        prompt_version="v1",
        model="claude-haiku-4-5",
        is_fallback=False,
        created_at=SUMMARY_CREATED_AT,
    )


CUSTOMERS = (
    DimCustomer(
        customer_id=CustomerId.FRESHMART,
        display_name="Fresh Mart",
        source_dataset="FreshRetailNet-50K",
        unit_label="relative units",
        has_stockout_data=True,
        service_level_z=1.0,
        skip_promo_days=False,
        attribution=(
            "Data: FreshRetailNet-50K by Dingdong-Inc, licensed CC BY 4.0 "
            "(https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)"
        ),
    ),
    DimCustomer(
        customer_id=CustomerId.BIGBOX,
        display_name="Big Box",
        source_dataset="M5 Forecasting",
        unit_label="units",
        has_stockout_data=False,
        service_level_z=1.65,
        skip_promo_days=True,
        attribution=None,
    ),
)

STORES = (
    DimStore(customer_id=CustomerId.FRESHMART, store_id=FRESHMART_STORE, region="city_0"),
    DimStore(customer_id=CustomerId.BIGBOX, store_id=BIGBOX_STORE, region="CA"),
)

PRODUCTS = (
    DimProduct(
        customer_id=CustomerId.FRESHMART,
        product_id="117",
        category="6",
        category_path="6 › 4 › 28 › 1",
        is_giveaway=False,
    ),
    DimProduct(
        customer_id=CustomerId.FRESHMART,
        product_id="70",
        category="6",
        category_path="6 › 4 › 28 › 81",
        is_giveaway=False,
    ),
    DimProduct(
        customer_id=CustomerId.FRESHMART,
        product_id="4",
        category="2",
        category_path="2 › 29 › 78 › 82",
        is_giveaway=False,
    ),
    DimProduct(
        customer_id=CustomerId.BIGBOX,
        product_id="FOODS_3_090",
        category="FOODS",
        category_path="FOODS › FOODS_3",
        is_giveaway=False,
    ),
    DimProduct(
        customer_id=CustomerId.BIGBOX,
        product_id="FOODS_3_586",
        category="FOODS",
        category_path="FOODS › FOODS_3",
        is_giveaway=False,
    ),
    DimProduct(
        customer_id=CustomerId.BIGBOX,
        product_id="FOODS_3_252",
        category="FOODS",
        category_path="FOODS › FOODS_3",
        is_giveaway=False,
    ),
)

CURATED_SERIES = (
    CuratedSeries(
        customer_id=CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="117",
        reason="top_seller",
    ),
    CuratedSeries(
        customer_id=CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="70",
        reason="top_seller",
    ),
    CuratedSeries(
        customer_id=CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="4",
        reason="eval_case",
    ),
    CuratedSeries(
        customer_id=CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_090",
        reason="top_seller",
    ),
    CuratedSeries(
        customer_id=CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_586",
        reason="top_seller",
    ),
    CuratedSeries(
        customer_id=CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_252",
        reason="top_seller",
    ),
)

SALES = (
    *_freshmart_sales(
        "117",
        units=(4.6, 4.9, 5.2, 6.3, 6.6, 4.8, 4.7, 5.1, 5.4, 5.8, 7.0, 7.3, 5.5, 5.6),
        stockout_hours=(1, 0, 2, 3, 2, 0, 1, 2, 1, 3, 4, 3, 1, 2),
        discount_rates=(0, 0, 0, 0.1, 0.1, 0, 0, 0, 0, 0, 0.1, 0.1, 0, 0),
    ),
    *_freshmart_sales(
        "70",
        units=(4.8, 4.6, 5.0, 6.1, 6.4, 4.5, 4.7, 4.7, 4.9, 4.8, 6.2, 6.0, 4.6, 4.4),
        stockout_hours=(0, 1, 0, 2, 1, 0, 0, 1, 0, 1, 3, 2, 0, 1),
        discount_rates=(0,) * 14,
    ),
    *_freshmart_sales(
        "4",
        units=(5.3, 5.1, 5.6, 6.8, 7.0, 5.2, 5.0, 7.6, 7.4, 8.1, 9.6, 9.9, 7.5, 7.3),
        stockout_hours=(0, 0, 1, 2, 2, 0, 0, 1, 2, 2, 3, 4, 1, 1),
        discount_rates=(0,) * 7 + (0.2,) * 7,
    ),
    *_bigbox_sales(
        "FOODS_3_090",
        units=(101, 95, 98, 104, 118, 135, 128, 99, 93, 100, 101, 116, 133, 124),
        prices=(1.68,) * 14,
        is_promo=(False,) * 14,
    ),
    *_bigbox_sales(
        "FOODS_3_586",
        units=(58, 55, 60, 62, 70, 80, 76, 57, 0, 59, 61, 69, 78, 74),
        prices=(1.60,) * 14,
        is_promo=(False,) * 14,
    ),
    *_bigbox_sales(
        "FOODS_3_252",
        units=(40, 38, 41, 43, 49, 52, 50, 41, 39, 42, 44, 50, 84, 80),
        prices=(1.58,) * 12 + (1.28,) * 2,
        is_promo=(False,) * 12 + (None,) * 2,
    ),
)

FORECASTS = (
    *_forecasts(
        CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="117",
        as_of_date=FRESHMART_AS_OF,
        units=(4.99, 5.3, 5.66, 6.84, 7.15, 5.3, 5.3),
    ),
    *_forecasts(
        CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="70",
        as_of_date=FRESHMART_AS_OF,
        units=(4.73, 4.73, 4.88, 6.13, 6.18, 4.53, 4.53),
    ),
    *_forecasts(
        CustomerId.FRESHMART,
        store_id=FRESHMART_STORE,
        product_id="4",
        as_of_date=FRESHMART_AS_OF,
        units=(7.03, 6.81, 7.46, 8.93, 9.2, 6.92, 6.7),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_090",
        as_of_date=BIGBOX_AS_OF,
        units=(99.58, 93.6, 98.58, 102.07, 116.51, 133.44, 125.47),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_586",
        as_of_date=BIGBOX_AS_OF,
        units=(57.61, 55.11, 59.62, 61.62, 69.63, 79.15, 75.15),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        store_id=BIGBOX_STORE,
        product_id="FOODS_3_252",
        as_of_date=BIGBOX_AS_OF,
        units=(40.09, 38.11, 41.08, 43.06, 49.0, 51.48, 49.5),
    ),
)

_FRESHMART_117 = _recommendation(
    CustomerId.FRESHMART,
    store_id=FRESHMART_STORE,
    product_id="117",
    as_of_date=FRESHMART_AS_OF,
    forecast_total=40.54,
    safety_buffer=2.29,
    last_7d_units=41.7,
    action=Action.HOLD,
)
_FRESHMART_70 = _recommendation(
    CustomerId.FRESHMART,
    store_id=FRESHMART_STORE,
    product_id="70",
    as_of_date=FRESHMART_AS_OF,
    forecast_total=35.71,
    safety_buffer=1.89,
    last_7d_units=35.6,
    action=Action.HOLD,
)
_FRESHMART_4 = _recommendation(
    CustomerId.FRESHMART,
    store_id=FRESHMART_STORE,
    product_id="4",
    as_of_date=FRESHMART_AS_OF,
    forecast_total=53.05,
    safety_buffer=4.21,
    last_7d_units=57.4,
    action=Action.HOLD,
)
_BIGBOX_090 = _recommendation(
    CustomerId.BIGBOX,
    store_id=BIGBOX_STORE,
    product_id="FOODS_3_090",
    as_of_date=BIGBOX_AS_OF,
    forecast_total=769.25,
    safety_buffer=64.63,
    last_7d_units=766,
    action=Action.HOLD,
)
_BIGBOX_586 = _recommendation(
    CustomerId.BIGBOX,
    store_id=BIGBOX_STORE,
    product_id="FOODS_3_586",
    as_of_date=BIGBOX_AS_OF,
    forecast_total=457.89,
    safety_buffer=38.24,
    last_7d_units=398,
    action=Action.INCREASE,
)
_BIGBOX_252 = _recommendation(
    CustomerId.BIGBOX,
    store_id=BIGBOX_STORE,
    product_id="FOODS_3_252",
    as_of_date=BIGBOX_AS_OF,
    forecast_total=312.32,
    safety_buffer=21.26,
    last_7d_units=380,
    action=Action.DECREASE,
)

RECOMMENDATIONS = (
    _FRESHMART_117,
    _FRESHMART_70,
    _FRESHMART_4,
    _BIGBOX_090,
    _BIGBOX_586,
    _BIGBOX_252,
)

SUMMARIES = (
    _summary(
        _FRESHMART_117,
        window_days=7,
        headline="Sales up 12% on last week; hold the order near last week's level.",
        drivers=[
            (
                "Sold 41.7 relative units in the last 7 days, up 12% on the week before.",
                ["window_units", "window_change_pct"],
            ),
            ("Saturday and Sunday sell about 30% more than weekdays.", ["peak_weekday"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _FRESHMART_117,
        window_days=14,
        headline="Two weeks of mild growth; hold the order at 42.83 relative units.",
        drivers=[
            ("Sold 78.8 relative units in 14 days, rising week on week.", ["window_units"]),
            (
                "Stockouts were short: 12 of 14 days had some, none over 4 hours.",
                ["stockout_share"],
            ),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _FRESHMART_117,
        window_days=28,
        headline="Mild growth over 14 days; hold the order at 42.83 relative units.",
        drivers=[
            ("The last 7 days ran 6% above the 14-day daily average.", ["trend_ratio"]),
            (
                "Forecast of 40.54 relative units plus a 2.29 relative unit safety buffer.",
                ["forecast_total", "safety_buffer"],
            ),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT, SHORT_HISTORY_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _FRESHMART_70,
        window_days=7,
        headline="Steady week; keep the order close to last week's sales.",
        drivers=[
            (
                "Sold 35.6 relative units, about the same as the week before.",
                ["window_units", "window_change_pct"],
            ),
            ("Forecast of 35.71 relative units for the next 7 days.", ["forecast_total"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_70,
        window_days=14,
        headline="Two flat weeks; hold the order at 37.6 relative units.",
        drivers=[
            ("Weekly sales moved less than 2% over 14 days.", ["window_change_pct"]),
            ("Stockouts stayed short, 3 hours at most.", ["stockout_share"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_70,
        window_days=28,
        headline="Stable demand over 14 days; no change needed.",
        drivers=[
            ("Daily sales stayed between 4.4 and 6.4 relative units.", ["daily_range"]),
            ("Weekends peak at about 6 relative units a day.", ["peak_weekday"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT, SHORT_HISTORY_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_4,
        window_days=7,
        headline="Discount lifted sales 44%; the forecast keeps the lift, so hold.",
        drivers=[
            (
                "A 20% discount ran all 7 days, lifting sales to 57.4 relative units.",
                ["promo_days", "window_units"],
            ),
            (
                "The forecast of 53.05 relative units includes the discount days.",
                ["forecast_total", "promo_days"],
            ),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT, DISCOUNT_CAVEAT],
        confidence=Confidence.LOW,
    ),
    _summary(
        _FRESHMART_4,
        window_days=14,
        headline="A discount week lifted sales 44%; the order assumes the lift continues.",
        drivers=[
            ("Sales rose 44% in the discount week.", ["promo_lift"]),
            ("The full-price week before sold 40.0 relative units.", ["prior_window_units"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT, DISCOUNT_CAVEAT],
        confidence=Confidence.LOW,
    ),
    _summary(
        _FRESHMART_4,
        window_days=28,
        headline="A full-price week, then a discount spike; hold at 57.26 relative units.",
        drivers=[
            ("The full-price week sold 40.0 relative units.", ["prior_window_units"]),
            ("The 20% discount week sold 57.4 relative units.", ["promo_lift", "window_units"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT, DISCOUNT_CAVEAT, SHORT_HISTORY_CAVEAT],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_090,
        window_days=7,
        headline="Steady top seller; hold the order near last week's 766 units.",
        drivers=[
            ("Sold 766 units, about 2% below the week before.", ["window_units"]),
            ("Saturday is the busiest day, at about 135 units.", ["peak_weekday"]),
        ],
        caveats=[],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_090,
        window_days=14,
        headline="Two steady weeks; no change to the order.",
        drivers=[
            ("Weekly sales held between 766 and 779 units.", ["window_units"]),
            ("No unexplained zero-sales days.", ["unexplained_zero_days"]),
        ],
        caveats=[],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_090,
        window_days=28,
        headline="Steady demand over 14 days; order 833.88 units including the safety buffer.",
        drivers=[
            ("Forecast of 769.25 units for the next 7 days.", ["forecast_total"]),
            ("A 64.63 unit safety buffer covers day-to-day swings.", ["safety_buffer"]),
        ],
        caveats=[SHORT_HISTORY_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_586,
        window_days=7,
        headline="An unexplained zero-sales day hid demand; order more.",
        drivers=[
            (
                "Sold 398 units, but Tuesday 17 May sold nothing.",
                ["window_units", "unexplained_zero_days"],
            ),
            ("Other days matched the week before, about 66 units a day.", ["window_units"]),
        ],
        caveats=[ZERO_SALES_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_586,
        window_days=14,
        headline="Demand held steady apart from one unexplained zero-sales day.",
        drivers=[
            ("The forecast skips the zero-sales day on 17 May.", ["unexplained_zero_days"]),
            ("Weekends sell about 25% more than weekdays.", ["peak_weekday"]),
        ],
        caveats=[ZERO_SALES_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_586,
        window_days=28,
        headline="Steady demand; the forecast skips one unexplained zero-sales day.",
        drivers=[
            ("Forecast of 457.89 units for the next 7 days.", ["forecast_total"]),
            ("Last week's 398 units understate demand.", ["window_units", "unexplained_zero_days"]),
        ],
        caveats=[ZERO_SALES_CAVEAT, SHORT_HISTORY_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_252,
        window_days=7,
        headline="A weekend price cut lifted sales; order nearer full-price demand.",
        drivers=[
            (
                "Price fell from 1.58 to 1.28 on 21 May, and weekend sales rose 61%.",
                ["price_change", "promo_lift"],
            ),
            ("The forecast uses full-price days only.", ["promo_days"]),
        ],
        caveats=[PRICE_CUT_CAVEAT],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_252,
        window_days=14,
        headline="Sales jumped after a price cut; the forecast assumes full price.",
        drivers=[
            (
                "Sold 380 units last week, 164 of them in 2 days at the lower price.",
                ["window_units", "promo_days"],
            ),
            ("Full-price days averaged about 44 units.", ["promo_days"]),
        ],
        caveats=[PRICE_CUT_CAVEAT],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_252,
        window_days=28,
        headline="A weekend price cut lifted sales above the 14-day norm.",
        drivers=[
            ("Price fell from 1.58 to 1.28 on 21 May.", ["price_change"]),
            ("Forecast of 312.32 units, based on full-price days.", ["forecast_total"]),
        ],
        caveats=[PRICE_CUT_CAVEAT, SHORT_HISTORY_CAVEAT],
        confidence=Confidence.LOW,
    ),
)
