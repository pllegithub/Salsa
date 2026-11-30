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
    store_id: str,
    product_id: str,
    as_of_date: datetime.date,
    *,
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
    window_days: WindowDays,
    *,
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
        units=(98, 92, 95, 104, 121, 140, 132, 96, 90, 101, 99, 118, 138, 128),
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
        units=(40, 38, 41, 43, 49, 52, 50, 52, 50, 55, 57, 66, 75, 70),
        prices=(1.58,) * 5 + (1.28,) * 9,
        is_promo=(False,) * 5 + (None,) * 9,
    ),
)

FORECASTS = (
    *_forecasts(
        CustomerId.FRESHMART,
        FRESHMART_STORE,
        "117",
        FRESHMART_AS_OF,
        (6.2, 6.5, 6.9, 8.3, 8.7, 6.4, 6.5),
    ),
    *_forecasts(
        CustomerId.FRESHMART,
        FRESHMART_STORE,
        "70",
        FRESHMART_AS_OF,
        (4.7, 4.8, 4.9, 6.1, 6.2, 4.6, 4.6),
    ),
    *_forecasts(
        CustomerId.FRESHMART,
        FRESHMART_STORE,
        "4",
        FRESHMART_AS_OF,
        (5.6, 5.4, 5.9, 7.1, 7.3, 5.5, 5.3),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        BIGBOX_STORE,
        "FOODS_3_090",
        BIGBOX_AS_OF,
        (95, 90, 97, 100, 118, 136, 128),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        BIGBOX_STORE,
        "FOODS_3_586",
        BIGBOX_AS_OF,
        (58, 55, 60, 62, 70, 79, 75),
    ),
    *_forecasts(
        CustomerId.BIGBOX,
        BIGBOX_STORE,
        "FOODS_3_252",
        BIGBOX_AS_OF,
        (41, 38, 41, 44, 49, 56, 53),
    ),
)

_FRESHMART_117 = _recommendation(
    CustomerId.FRESHMART,
    FRESHMART_STORE,
    "117",
    FRESHMART_AS_OF,
    forecast_total=49.5,
    safety_buffer=2.29,
    last_7d_units=41.7,
    action=Action.INCREASE,
)
_FRESHMART_70 = _recommendation(
    CustomerId.FRESHMART,
    FRESHMART_STORE,
    "70",
    FRESHMART_AS_OF,
    forecast_total=35.9,
    safety_buffer=1.89,
    last_7d_units=35.6,
    action=Action.HOLD,
)
_FRESHMART_4 = _recommendation(
    CustomerId.FRESHMART,
    FRESHMART_STORE,
    "4",
    FRESHMART_AS_OF,
    forecast_total=42.1,
    safety_buffer=4.21,
    last_7d_units=57.4,
    action=Action.DECREASE,
)
_BIGBOX_090 = _recommendation(
    CustomerId.BIGBOX,
    BIGBOX_STORE,
    "FOODS_3_090",
    BIGBOX_AS_OF,
    forecast_total=764,
    safety_buffer=78.41,
    last_7d_units=770,
    action=Action.HOLD,
)
_BIGBOX_586 = _recommendation(
    CustomerId.BIGBOX,
    BIGBOX_STORE,
    "FOODS_3_586",
    BIGBOX_AS_OF,
    forecast_total=459,
    safety_buffer=38.24,
    last_7d_units=398,
    action=Action.INCREASE,
)
_BIGBOX_252 = _recommendation(
    CustomerId.BIGBOX,
    BIGBOX_STORE,
    "FOODS_3_252",
    BIGBOX_AS_OF,
    forecast_total=322,
    safety_buffer=18.37,
    last_7d_units=425,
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
        7,
        headline="Sales up 12% on last week; order more for the coming week.",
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
        14,
        headline="Two weeks of growth point to a larger order.",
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
        28,
        headline="Sales trending up over the month; order 51.79 relative units.",
        drivers=[
            ("The last 7 days ran above the 28-day weekly average.", ["trend_ratio"]),
            (
                "Forecast of 49.5 relative units plus a 2.29 safety buffer.",
                ["forecast_total", "safety_buffer"],
            ),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _FRESHMART_70,
        7,
        headline="Steady week; keep the order close to last week's sales.",
        drivers=[
            (
                "Sold 35.6 relative units, about the same as the week before.",
                ["window_units", "window_change_pct"],
            ),
            ("Forecast of 35.9 relative units for the next 7 days.", ["forecast_total"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_70,
        14,
        headline="Two flat weeks; hold the order at 37.79 relative units.",
        drivers=[
            ("Weekly sales moved less than 2% over 14 days.", ["window_change_pct"]),
            ("Stockouts stayed short, 3 hours at most.", ["stockout_share"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_70,
        28,
        headline="Stable demand all month; no change needed.",
        drivers=[
            ("Daily sales stayed between 4.4 and 6.4 relative units.", ["daily_range"]),
            ("Weekends peak at about 6 relative units a day.", ["peak_weekday"]),
        ],
        caveats=[RELATIVE_UNITS_CAVEAT],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _FRESHMART_4,
        7,
        headline="Discount lifted sales 44%; order less as demand returns to normal.",
        drivers=[
            (
                "A 20% discount ran all 7 days, lifting sales to 57.4 relative units.",
                ["promo_days", "window_units"],
            ),
            (
                "At full price the week before, it sold 40.0 relative units.",
                ["prior_window_units"],
            ),
        ],
        caveats=[
            RELATIVE_UNITS_CAVEAT,
            "Assumes the discount ends; planned promotions are unknown.",
        ],
        confidence=Confidence.LOW,
    ),
    _summary(
        _FRESHMART_4,
        14,
        headline="A discount week inflated recent sales; plan for normal demand.",
        drivers=[
            ("Sales rose 44% in the discount week.", ["promo_lift"]),
            ("The full-price week before sold 40.0 relative units.", ["prior_window_units"]),
        ],
        caveats=[
            RELATIVE_UNITS_CAVEAT,
            "Assumes the discount ends; planned promotions are unknown.",
        ],
        confidence=Confidence.LOW,
    ),
    _summary(
        _FRESHMART_4,
        28,
        headline="Steady sales, then a discount spike; order below last week.",
        drivers=[
            ("Full-price weeks sold about 40 relative units.", ["prior_window_units"]),
            ("The 20% discount week sold 57.4 relative units.", ["promo_lift", "window_units"]),
        ],
        caveats=[
            RELATIVE_UNITS_CAVEAT,
            "Assumes the discount ends; planned promotions are unknown.",
        ],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_090,
        7,
        headline="Steady top seller; hold the order near last week's 770 units.",
        drivers=[
            ("Sold 770 units, about 2% below the week before.", ["window_units"]),
            ("Saturday is the busiest day, at about 140 units.", ["peak_weekday"]),
        ],
        caveats=[],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_090,
        14,
        headline="Two steady weeks; no change to the order.",
        drivers=[
            ("Weekly sales held between 770 and 782 units.", ["window_units"]),
            ("No unexplained zero-sales days.", ["unexplained_zero_days"]),
        ],
        caveats=[],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_090,
        28,
        headline="Stable demand all month; order 842 units including the safety buffer.",
        drivers=[
            ("Forecast of 764 units for the next 7 days.", ["forecast_total"]),
            ("A 78 unit safety buffer covers day-to-day swings.", ["safety_buffer"]),
        ],
        caveats=[],
        confidence=Confidence.HIGH,
    ),
    _summary(
        _BIGBOX_586,
        7,
        headline="An unexplained zero-sales day hid demand; order more.",
        drivers=[
            (
                "Sold 398 units, but Tuesday 17 May sold nothing.",
                ["window_units", "unexplained_zero_days"],
            ),
            ("Other days matched the week before, about 66 units a day.", ["window_units"]),
        ],
        caveats=["The zero-sales day is probably an empty shelf; the data can't confirm it."],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_586,
        14,
        headline="Demand held steady apart from one unexplained zero-sales day.",
        drivers=[
            ("The forecast skips the zero-sales day on 17 May.", ["unexplained_zero_days"]),
            ("Weekends sell about 30% more than weekdays.", ["peak_weekday"]),
        ],
        caveats=["The zero-sales day is probably an empty shelf; the data can't confirm it."],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_586,
        28,
        headline="Steady demand; the forecast skips one unexplained zero-sales day.",
        drivers=[
            ("Forecast of 459 units for the next 7 days.", ["forecast_total"]),
            ("Last week's 398 units understate demand.", ["window_units", "unexplained_zero_days"]),
        ],
        caveats=["The zero-sales day is probably an empty shelf; the data can't confirm it."],
        confidence=Confidence.MEDIUM,
    ),
    _summary(
        _BIGBOX_252,
        7,
        headline="A price cut lifted sales 36%; order nearer full-price demand.",
        drivers=[
            (
                "Price fell from 1.58 to 1.28 on 14 May, and sales rose 36%.",
                ["price_change", "window_change_pct"],
            ),
            ("The forecast uses full-price days only.", ["promo_days"]),
        ],
        caveats=["The cut is 9 days old: it may be a promotion or a permanent markdown."],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_252,
        14,
        headline="Sales jumped after a price cut; the forecast assumes full price.",
        drivers=[
            ("Sold 425 units last week at the lower price.", ["window_units"]),
            ("Full-price days averaged about 42 units.", ["promo_days"]),
        ],
        caveats=["The cut is 9 days old: it may be a promotion or a permanent markdown."],
        confidence=Confidence.LOW,
    ),
    _summary(
        _BIGBOX_252,
        28,
        headline="A recent price cut lifted sales above the monthly norm.",
        drivers=[
            ("Price fell from 1.58 to 1.28 on 14 May.", ["price_change"]),
            ("Forecast of 322 units, based on full-price days.", ["forecast_total"]),
        ],
        caveats=["The cut is 9 days old: it may be a promotion or a permanent markdown."],
        confidence=Confidence.LOW,
    ),
)
