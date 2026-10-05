"""Tables behind the dashboard charts.

Each function takes the sales returned by clean_sales() and returns a small
table that a chart can draw directly. Revenue is net: cancellations are
negative rows, so they are subtracted.
"""

import pandas as pd

WEEKDAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def weekly_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """Return net revenue per week. A week runs from Monday to Sunday.

    Weeks without sales are included with revenue 0, so that the line does not
    jump over them. The first and the last week can be shorter than 7 days.
    """
    revenue = _revenue(df).set_axis(df["invoice_date"])
    # "W-MON" with left/left: each week starts on Monday and is labelled by it.
    weekly = revenue.resample("W-MON", label="left", closed="left").sum()
    return weekly.rename_axis("week").reset_index(name="revenue")


def top_products(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Return the n products with the highest net revenue, highest first.

    The "product" column is the stock code followed by a description,
    because a code alone means nothing to the reader.
    """
    sales = df.assign(revenue=_revenue(df))
    products = sales.groupby("stock_code").agg(
        description=("description", "first"),  # first non-empty description
        revenue=("revenue", "sum"),
    )
    top = products.nlargest(n, "revenue").reset_index()

    names = top["description"].fillna("").str.strip()
    top["product"] = (top["stock_code"] + " " + names).str.strip()
    return top[["product", "revenue"]]


def weekday_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """Return net revenue per day of the week, from Monday to Sunday.

    All seven days are returned. A day without sales has revenue 0.
    """
    by_day = _revenue(df).groupby(df["invoice_date"].dt.day_name()).sum()
    by_day = by_day.reindex(WEEKDAYS, fill_value=0.0)
    return by_day.rename_axis("weekday").reset_index(name="revenue")


def _revenue(df: pd.DataFrame) -> pd.Series:
    """Return the revenue of each row as a plain float column."""
    return (df["quantity"] * df["price"]).astype("float64")
