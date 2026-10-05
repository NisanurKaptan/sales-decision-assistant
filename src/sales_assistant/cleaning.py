"""Clean sales data returned by load_sales().

The goal is a table where every row is real customer demand.
Each rule, and the reason for it, is documented in docs/data_schema.md
("Open Decisions").
"""

import pandas as pd

from sales_assistant.loader import REQUIRED_COLUMNS

# Services, fees and accounting entries in the Online Retail II demo data.
# Other shops use other codes, so clean_sales() takes the list as a parameter.
DEMO_NON_PRODUCT_CODES = [
    "POST",
    "DOT",
    "M",
    "C2",
    "D",
    "S",
    "BANK CHARGES",
    "ADJUST",
    "ADJUST2",
    "AMAZONFEE",
    "TEST001",
    "TEST002",
    "CRUK",
    "B",
]


def clean_sales(
    df: pd.DataFrame, non_product_codes: list[str] = DEMO_NON_PRODUCT_CODES
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Remove rows that are not customer demand and return (clean_df, report).

    The report counts the rows removed by each rule. Rules run in this order,
    and each row is counted only by the first rule that removes it.
    Cancellations are kept as negative quantities, so that an order and its
    cancellation add up to zero.
    """
    report = {"rows_in": len(df)}

    df, report["missing_required"] = _drop(df, df[REQUIRED_COLUMNS].isna().any(axis=1))

    # "85123a" and "85123A" are the same product.
    df = df.assign(stock_code=df["stock_code"].str.strip().str.upper())

    codes = [code.upper() for code in non_product_codes]
    df, report["non_product_code"] = _drop(df, df["stock_code"].isin(codes))

    is_cancellation = df["invoice"].str.startswith("C")
    df, report["stock_adjustment"] = _drop(df, (df["quantity"] < 0) & ~is_cancellation)

    df, report["non_positive_price"] = _drop(df, df["price"] <= 0)

    df, report["duplicate"] = _drop(df, df.duplicated())

    report["rows_out"] = len(df)
    report["cancellations_kept"] = int(df["invoice"].str.startswith("C").sum())
    report["missing_customer_id_kept"] = int(df["customer_id"].isna().sum())

    return df.reset_index(drop=True), report


def _drop(df: pd.DataFrame, mask: pd.Series) -> tuple[pd.DataFrame, int]:
    """Remove the rows where mask is True and return how many were removed."""
    return df[~mask], int(mask.sum())
