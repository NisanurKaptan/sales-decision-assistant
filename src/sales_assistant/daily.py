"""Turn cleaned sales rows into one row per product per day.

Forecasting needs a regular time series: every product has a row for
every day, and a day without sales is a real 0, not a missing row.
"""

import pandas as pd

DAILY_COLUMNS = ["stock_code", "date", "quantity", "revenue"]


def daily_sku_sales(df: pd.DataFrame) -> pd.DataFrame:
    """Sum the sales returned by clean_sales() per product and day.

    Days without sales are added with quantity 0 and revenue 0. Each product
    starts on its own first sale day and ends on the last day in the data,
    because a product does not have zero demand before it exists.
    Cancellations are negative, so a day can have a negative net quantity.
    """
    if df.empty:
        return pd.DataFrame(columns=DAILY_COLUMNS)

    sales = df.assign(
        date=df["invoice_date"].dt.normalize(),  # 2009-12-01 07:45 -> 2009-12-01
        revenue=df["quantity"] * df["price"],
    )
    daily = sales.groupby(["stock_code", "date"], as_index=False)[
        ["quantity", "revenue"]
    ].sum()

    # One row for every product and day, including the days without sales.
    last_day = daily["date"].max()
    first_days = daily.groupby("stock_code")["date"].min()
    calendar = pd.concat(
        [
            pd.DataFrame({"stock_code": code, "date": pd.date_range(first, last_day)})
            for code, first in first_days.items()
        ],
        ignore_index=True,
    )

    # Days that are in the calendar but not in the sales get empty values.
    daily = calendar.merge(daily, on=["stock_code", "date"], how="left")
    daily["quantity"] = daily["quantity"].fillna(0).astype("Int64")
    daily["revenue"] = daily["revenue"].fillna(0).astype("float64")

    return daily[DAILY_COLUMNS]
