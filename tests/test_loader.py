from pathlib import Path

import pandas as pd
import pytest

from sales_assistant.loader import TEMPLATE_COLUMNS, load_sales

FIXTURES = Path(__file__).parent / "fixtures"

HEADER = "invoice,stock_code,description,quantity,invoice_date,price,customer_id\n"


def write_csv(tmp_path: Path, text: str) -> Path:
    """Write a small CSV for one test and return its path."""
    path = tmp_path / "sales.csv"
    path.write_text(text)
    return path


def test_valid_file_returns_template_columns():
    df = load_sales(FIXTURES / "valid_sales.csv")

    assert list(df.columns) == TEMPLATE_COLUMNS  # "country" is dropped
    assert len(df) == 6


def test_ids_are_strings_and_keep_leading_zeros():
    df = load_sales(FIXTURES / "valid_sales.csv")

    assert df.loc[2, "customer_id"] == "01234"
    assert df.loc[2, "stock_code"] == "85123A"
    assert df.loc[5, "invoice"] == "C489449"


def test_columns_have_template_types():
    df = load_sales(FIXTURES / "valid_sales.csv")

    assert pd.api.types.is_datetime64_any_dtype(df["invoice_date"])
    assert pd.api.types.is_integer_dtype(df["quantity"])
    assert pd.api.types.is_float_dtype(df["price"])
    assert df.loc[5, "quantity"] == -12


def test_empty_values_are_kept_for_cleaning():
    df = load_sales(FIXTURES / "valid_sales.csv")

    assert pd.isna(df.loc[3, "customer_id"])
    assert pd.isna(df.loc[4, "description"])


def test_missing_optional_columns_are_added(tmp_path):
    path = write_csv(
        tmp_path,
        "invoice,stock_code,quantity,invoice_date,price\n"
        "489434,85048,12,2009-12-01 07:45:00,6.95\n",
    )

    df = load_sales(path)

    assert list(df.columns) == TEMPLATE_COLUMNS
    assert pd.isna(df.loc[0, "description"])


def test_missing_required_columns_raise(tmp_path):
    path = write_csv(
        tmp_path,
        "invoice,stock_code,invoice_date\n489434,85048,2009-12-01 07:45:00\n",
    )

    with pytest.raises(ValueError, match="quantity, price"):
        load_sales(path)


def test_invalid_date_raises(tmp_path):
    path = write_csv(
        tmp_path,
        HEADER + "489434,85048,GLASS BALL,12,not-a-date,6.95,13085\n",
    )

    with pytest.raises(ValueError, match="invoice_date"):
        load_sales(path)


def test_decimal_quantity_raises(tmp_path):
    path = write_csv(
        tmp_path,
        HEADER + "489434,85048,GLASS BALL,1.5,2009-12-01 07:45:00,6.95,13085\n",
    )

    with pytest.raises(ValueError, match="quantity"):
        load_sales(path)
