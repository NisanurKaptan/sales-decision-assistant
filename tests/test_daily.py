import pandas as pd
import pytest

from sales_assistant.daily import DAILY_COLUMNS, daily_sku_sales

VALID_ROW = {
    "invoice": "489434",
    "stock_code": "85048",
    "description": "GLASS BALL",
    "quantity": 12,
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


def test_rows_of_the_same_product_and_day_are_summed():
    df = make_sales(
        {"invoice_date": "2009-12-01 07:45:00", "quantity": 12},
        {"invoice_date": "2009-12-01 16:30:00", "quantity": 3},
    )

    daily = daily_sku_sales(df)

    assert list(daily.columns) == DAILY_COLUMNS
    assert len(daily) == 1
    assert daily.loc[0, "date"] == pd.Timestamp("2009-12-01")
    assert daily.loc[0, "quantity"] == 15
    assert daily.loc[0, "revenue"] == pytest.approx(30.0)  # 15 units * 2.0


def test_days_without_sales_are_filled_with_zero():
    df = make_sales(
        {"invoice_date": "2009-12-01 07:45:00", "quantity": 10},
        {"invoice_date": "2009-12-04 07:45:00", "quantity": 5},
    )

    daily = daily_sku_sales(df)

    assert daily["date"].dt.day.tolist() == [1, 2, 3, 4]
    assert daily["quantity"].tolist() == [10, 0, 0, 5]
    assert daily["revenue"].tolist() == [20.0, 0.0, 0.0, 10.0]


def test_product_starts_on_its_first_sale_day():
    df = make_sales(
        {"stock_code": "OLD", "invoice_date": "2009-12-01 07:45:00"},
        {"stock_code": "NEW", "invoice_date": "2009-12-03 07:45:00"},
    )

    daily = daily_sku_sales(df)
    new = daily[daily["stock_code"] == "NEW"]

    assert new["date"].dt.day.tolist() == [3]  # no zero rows before its first sale


def test_every_product_ends_on_the_last_day_in_the_data():
    df = make_sales(
        {"stock_code": "OLD", "invoice_date": "2009-12-01 07:45:00"},
        {"stock_code": "NEW", "invoice_date": "2009-12-03 07:45:00"},
    )

    daily = daily_sku_sales(df)
    old = daily[daily["stock_code"] == "OLD"]

    assert old["date"].dt.day.tolist() == [1, 2, 3]
    assert old["quantity"].tolist() == [12, 0, 0]  # stopped selling, still counted


def test_cancellation_on_the_same_day_gives_net_zero():
    df = make_sales(
        {"invoice": "489434", "quantity": 12},
        {"invoice": "C489449", "quantity": -12},
    )

    daily = daily_sku_sales(df)

    assert daily["quantity"].tolist() == [0]
    assert daily["revenue"].tolist() == [0.0]


def test_cancellation_on_a_later_day_stays_negative():
    df = make_sales(
        {"invoice": "489434", "invoice_date": "2009-12-01 07:45:00", "quantity": 12},
        {"invoice": "C489449", "invoice_date": "2009-12-02 09:00:00", "quantity": -12},
    )

    daily = daily_sku_sales(df)

    assert daily["quantity"].tolist() == [12, -12]


def test_totals_do_not_change():
    df = make_sales(
        {"stock_code": "A", "invoice_date": "2009-12-01 07:45:00", "quantity": 4},
        {"stock_code": "A", "invoice_date": "2009-12-05 07:45:00", "quantity": 6},
        {"stock_code": "B", "invoice_date": "2009-12-03 07:45:00", "quantity": 1},
    )

    daily = daily_sku_sales(df)

    assert daily["quantity"].sum() == df["quantity"].sum()
    assert daily["revenue"].sum() == pytest.approx((df["quantity"] * df["price"]).sum())


def test_empty_table_returns_empty_daily_table():
    df = make_sales({}).iloc[0:0]

    daily = daily_sku_sales(df)

    assert list(daily.columns) == DAILY_COLUMNS
    assert len(daily) == 0


def test_two_products_get_separate_rows():
    df = make_sales(
        {"stock_code": "A", "invoice_date": "2009-12-01 07:45:00"},
        {"stock_code": "B", "invoice_date": "2009-12-01 07:45:00"},
    )

    daily = daily_sku_sales(df)

    assert len(daily) == 2
