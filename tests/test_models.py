import re
from importlib.resources import files

from pydantic import BaseModel

from salsa.models import (
    BacktestMetrics,
    CuratedSeries,
    DimCustomer,
    DimProduct,
    DimStore,
    FactSalesDaily,
    FactSheet,
    ForecastDaily,
    OrderRecommendation,
    Summary,
)

MODEL_BY_TABLE: dict[str, type[BaseModel]] = {
    "dim_customer": DimCustomer,
    "dim_store": DimStore,
    "dim_product": DimProduct,
    "curated_series": CuratedSeries,
    "fact_sales_daily": FactSalesDaily,
    "forecast_daily": ForecastDaily,
    "order_recommendation": OrderRecommendation,
    "fact_sheet": FactSheet,
    "summary": Summary,
    "backtest_metrics": BacktestMetrics,
}

TABLE_PATTERN = re.compile(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", re.DOTALL)
CONSTRAINT_KEYWORDS = frozenset(
    {"PRIMARY", "FOREIGN", "REFERENCES", "CHECK", "UNIQUE", "CONSTRAINT"}
)


def _ddl_columns() -> dict[str, list[str]]:
    ddl = files("salsa.models").joinpath("schema.sql").read_text(encoding="utf-8")
    columns_by_table = {}
    for table, body in TABLE_PATTERN.findall(ddl):
        first_words = [line.split()[0] for line in body.splitlines() if line.strip()]
        columns_by_table[table] = [
            word
            for word in first_words
            if word not in CONSTRAINT_KEYWORDS and not word.startswith("--")
        ]
    return columns_by_table


def test_models_match_ddl_columns() -> None:
    model_fields = {table: list(model.model_fields) for table, model in MODEL_BY_TABLE.items()}
    assert _ddl_columns() == model_fields
