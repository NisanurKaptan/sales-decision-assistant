import pandas as pd

from sales_assistant.cleaning import clean_sales

VALID_ROW = {
    "invoice": "489434",
    "stock_code": "85048",
    "description": "GLASS BALL",
    "quantity": 12,
    "invoice_date": "2009-12-01 07:45:00",
    "price": 6.95,
    "customer_id": "13085",
}


def make_sales(*rows: dict) -> pd.DataFrame:
    """Build a small sales table with the types that load_sales() returns.

    Each row starts as VALID_ROW and replaces only the given values,
    so a test shows only the values that matter for it.
    """
    df = pd.DataFrame([{**VALID_ROW, **row} for row in rows])
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["quantity"] = df["quantity"].astype("Int64")
    df["price"] = df["price"].astype("float64")
    return df


def test_valid_rows_are_kept():
    df = make_sales({"invoice": "1"}, {"invoice": "2"})

    clean, report = clean_sales(df)

    assert len(clean) == 2
    assert report["rows_in"] == 2
    assert report["rows_out"] == 2


def test_rows_with_missing_required_values_are_removed():
    df = make_sales(
        {"invoice": "1"},
        {"invoice": "2", "price": None},
        {"invoice": "3", "quantity": None},
        {"invoice": "4", "stock_code": None},
    )

    clean, report = clean_sales(df)

    assert clean["invoice"].tolist() == ["1"]
    assert report["missing_required"] == 3


def test_stock_code_is_trimmed_and_uppercased():
    df = make_sales({"stock_code": " 85123a "})

    clean, _ = clean_sales(df)

    assert clean.loc[0, "stock_code"] == "85123A"


def test_non_product_codes_are_removed():
    df = make_sales(
        {"invoice": "1"},
        {"invoice": "2", "stock_code": "POST"},
        {"invoice": "3", "stock_code": "post"},  # matched after uppercasing
    )

    clean, report = clean_sales(df)

    assert clean["invoice"].tolist() == ["1"]
    assert report["non_product_code"] == 2


def test_non_product_codes_can_be_replaced():
    df = make_sales(
        {"invoice": "1", "stock_code": "POST"},
        {"invoice": "2", "stock_code": "SHIPPING"},
    )

    clean, report = clean_sales(df, non_product_codes=["shipping"])

    assert clean["stock_code"].tolist() == ["POST"]  # not in the new list
    assert report["non_product_code"] == 1


def test_cancellations_are_kept_as_negative_quantities():
    df = make_sales(
        {"invoice": "489434", "quantity": 12},
        {"invoice": "C489449", "quantity": -12},
    )

    clean, report = clean_sales(df)

    assert len(clean) == 2
    assert clean["quantity"].sum() == 0  # the order and its cancellation cancel out
    assert report["cancellations_kept"] == 1
    assert report["stock_adjustment"] == 0


def test_negative_quantity_without_cancellation_is_removed():
    df = make_sales(
        {"invoice": "1"},
        {"invoice": "2", "quantity": -5},
    )

    clean, report = clean_sales(df)

    assert clean["invoice"].tolist() == ["1"]
    assert report["stock_adjustment"] == 1


def test_non_positive_prices_are_removed():
    df = make_sales(
        {"invoice": "1"},
        {"invoice": "2", "price": 0.0},
        {"invoice": "3", "price": -1.5},
    )

    clean, report = clean_sales(df)

    assert clean["invoice"].tolist() == ["1"]
    assert report["non_positive_price"] == 2


def test_duplicates_are_removed_and_one_copy_is_kept():
    df = make_sales({}, {}, {})  # three identical rows

    clean, report = clean_sales(df)

    assert len(clean) == 1
    assert report["duplicate"] == 2


def test_missing_customer_id_is_kept():
    df = make_sales({"invoice": "1"}, {"invoice": "2", "customer_id": None})

    clean, report = clean_sales(df)

    assert len(clean) == 2
    assert report["missing_customer_id_kept"] == 1


def test_index_is_reset_after_rows_are_removed():
    df = make_sales({"invoice": "1", "price": 0.0}, {"invoice": "2"})

    clean, _ = clean_sales(df)

    assert clean.index.tolist() == [0]


def test_input_table_is_not_changed():
    df = make_sales({"stock_code": "85123a"}, {"invoice": "2", "price": 0.0})
    before = df.copy()

    clean_sales(df)

    pd.testing.assert_frame_equal(df, before)


def test_row_is_counted_only_by_the_first_rule():
    # This row breaks two rules: non-product code and zero price.
    df = make_sales({"stock_code": "POST", "price": 0.0})

    clean, report = clean_sales(df)

    assert len(clean) == 0
    assert report["non_product_code"] == 1  # runs first, removes the row
    assert report["non_positive_price"] == 0  # the row is already gone


def test_report_counts_add_up():
    df = make_sales(
        {"invoice": "1"},
        {"invoice": "2"},
        {"invoice": "3", "price": None},  # missing_required
        {"invoice": "4", "stock_code": "POST"},  # non_product_code
        {"invoice": "5", "quantity": -5},  # stock_adjustment
        {"invoice": "6", "price": 0.0},  # non_positive_price
        {"invoice": "1"},  # duplicate of the first row
    )

    clean, report = clean_sales(df)

    removed = (
        report["missing_required"]
        + report["non_product_code"]
        + report["stock_adjustment"]
        + report["non_positive_price"]
        + report["duplicate"]
    )

    assert removed == 5  # one row per rule
    assert report["rows_in"] - removed == report["rows_out"]
    assert report["rows_out"] == len(clean) == 2
