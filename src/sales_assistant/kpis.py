"""Summary numbers (KPIs) for cleaned sales data."""

from datetime import date

import pandas as pd


def sales_between(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Return the sales from start to end. Both days are included."""
    days = df["invoice_date"].dt.date  # drop the time, so the whole end day counts
    return df[(days >= start) & (days <= end)]


def sales_kpis(df: pd.DataFrame) -> dict[str, float]:
    """Calculate the main numbers for the sales returned by clean_sales().

    Revenue and units are net: cancellations are negative rows, so they are
    subtracted. An order is an invoice that is not a cancellation.
    """
    revenue = float((df["quantity"] * df["price"]).sum())
    is_cancellation = df["invoice"].str.startswith("C")
    orders = int(df.loc[~is_cancellation, "invoice"].nunique())

    return {
        "revenue": revenue,
        "units": int(df["quantity"].sum()),
        "orders": orders,
        # No orders means no average. 0 avoids a division by zero.
        "average_order_value": revenue / orders if orders else 0.0,
    }
