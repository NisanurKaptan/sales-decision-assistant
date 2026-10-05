from datetime import date

import pandas as pd
import pytest

from sales_assistant.kpis import sales_between, sales_kpis

VALID_ROW = {
    "invoice": "489434",
    "stock_code": "85048",
    "description": "GLASS BALL",
    "quantity": 10,
    "invoice_date": "2009-12-01 07:45:00",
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


def test_revenue_and_units_are_summed():
    df = make_sales(
        {"invoice": "1", "quantity": 10, "price": 2.0},
        {"invoice": "2", "quantity": 3, "price": 5.0},
    )

    kpis = sales_kpis(df)

    assert kpis["revenue"] == pytest.approx(35.0)  # 10 * 2.0 + 3 * 5.0
    assert kpis["units"] == 13


def test_cancellations_are_subtracted():
    df = make_sales(
        {"invoice": "1", "quantity": 10, "price": 2.0},
        {"invoice": "C2", "quantity": -4, "price": 2.0},
    )

    kpis = sales_kpis(df)

    assert kpis["revenue"] == pytest.approx(12.0)  # 20.0 - 8.0
    assert kpis["units"] == 6


def test_an_invoice_with_many_rows_is_one_order():
    df = make_sales(
        {"invoice": "1", "stock_code": "A"},
        {"invoice": "1", "stock_code": "B"},
        {"invoice": "2", "stock_code": "A"},
    )

    assert sales_kpis(df)["orders"] == 2


def test_cancellations_are_not_orders():
    df = make_sales({"invoice": "1"}, {"invoice": "C2", "quantity": -10})

    assert sales_kpis(df)["orders"] == 1


def test_average_order_value_is_revenue_per_order():
    df = make_sales(
        {"invoice": "1", "quantity": 10, "price": 2.0},
        {"invoice": "2", "quantity": 20, "price": 2.0},
    )

    assert sales_kpis(df)["average_order_value"] == pytest.approx(30.0)  # 60.0 / 2


def test_no_sales_gives_zeros():
    df = make_sales({}).iloc[0:0]

    assert sales_kpis(df) == {
        "revenue": 0.0,
        "units": 0,
        "orders": 0,
        "average_order_value": 0.0,
    }


def test_sales_between_includes_the_first_and_the_last_day():
    df = make_sales(
        {"invoice": "1", "invoice_date": "2009-11-30 23:59:00"},
        {"invoice": "2", "invoice_date": "2009-12-01 00:00:00"},
        {"invoice": "3", "invoice_date": "2009-12-02 23:59:00"},  # late on the last day
        {"invoice": "4", "invoice_date": "2009-12-03 00:00:00"},
    )

    selected = sales_between(df, date(2009, 12, 1), date(2009, 12, 2))

    assert selected["invoice"].tolist() == ["2", "3"]
