import pandas as pd

from sales_assistant.charts import (
    WEEKDAYS,
    top_products,
    weekday_revenue,
    weekly_revenue,
)

VALID_ROW = {
    "invoice": "489434",
    "stock_code": "85048",
    "description": "GLASS BALL",
    "quantity": 10,
    "invoice_date": "2009-12-01 07:45:00",  # a Tuesday
    "price": 2.0,
    "customer_id": "13085",
}


def make_sales(*rows: dict) -> pd.DataFrame:
    """Build a small cleaned sales table. Each row starts as VALID_ROW."""
    df = pd.DataFrame([{**VALID_ROW, **row} for row in rows])
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["quantity"] = df["quantity"].astype("Int64")
    df["price"] = df["price"].astype("float64")
    return df


def test_weekly_revenue_sums_a_week_from_monday_to_sunday():
    df = make_sales(
        {"invoice_date": "2009-11-30 09:00:00"},  # Monday
        {"invoice_date": "2009-12-06 23:00:00"},  # Sunday of the same week
        {"invoice_date": "2009-12-07 09:00:00"},  # Monday of the next week
    )

    weekly = weekly_revenue(df)

    assert weekly["week"].tolist() == [
        pd.Timestamp("2009-11-30"),
        pd.Timestamp("2009-12-07"),
    ]
    assert weekly["revenue"].tolist() == [40.0, 20.0]


def test_weekly_revenue_includes_weeks_without_sales():
    df = make_sales(
        {"invoice_date": "2009-12-01 09:00:00"},
        {"invoice_date": "2009-12-15 09:00:00"},  # two weeks later
    )

    weekly = weekly_revenue(df)

    assert weekly["revenue"].tolist() == [20.0, 0.0, 20.0]


def test_weekly_revenue_subtracts_cancellations():
    df = make_sales(
        {"invoice": "1", "quantity": 10},
        {"invoice": "C2", "quantity": -4},
    )

    assert weekly_revenue(df)["revenue"].tolist() == [12.0]  # 20.0 - 8.0


def test_top_products_are_sorted_by_revenue():
    df = make_sales(
        {"stock_code": "A", "description": "SMALL", "quantity": 1},
        {"stock_code": "B", "description": "BIG", "quantity": 50},
        {"stock_code": "C", "description": "MIDDLE", "quantity": 5},
        {"stock_code": "C", "description": "MIDDLE", "quantity": 5},
    )

    top = top_products(df, n=2)

    assert top["product"].tolist() == ["B BIG", "C MIDDLE"]
    assert top["revenue"].tolist() == [100.0, 20.0]


def test_top_products_work_without_a_description():
    df = make_sales({"stock_code": "A", "description": None})

    assert top_products(df)["product"].tolist() == ["A"]


def test_weekday_revenue_returns_all_seven_days_in_order():
    df = make_sales(
        {"invoice_date": "2009-12-01 09:00:00"},  # Tuesday
        {"invoice_date": "2009-12-08 09:00:00"},  # Tuesday
        {"invoice_date": "2009-12-04 09:00:00"},  # Friday
    )

    by_day = weekday_revenue(df)

    assert by_day["weekday"].tolist() == WEEKDAYS
    assert by_day["revenue"].tolist() == [0.0, 40.0, 0.0, 0.0, 20.0, 0.0, 0.0]
