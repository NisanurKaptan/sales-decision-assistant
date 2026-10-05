"""Reorder points: at which stock level a product should be ordered again."""

import numpy as np
import pandas as pd

# Service level: the share of lead times without running out of stock.
# The factor says how many standard deviations of extra stock that needs
# (z-value of the normal distribution).
SAFETY_FACTORS = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}

REORDER_COLUMNS = [
    "stock_code",
    "forecast",
    "lead_time_demand",
    "safety_stock",
    "reorder_point",
    "weeks_used",
]


def reorder_points(
    forecast: pd.DataFrame, lead_time_weeks: float = 2, service_level: float = 0.95
) -> pd.DataFrame:
    """Calculate a reorder point for each product in the forecast table.

    `forecast` is the table returned by moving_average_forecast().
    `lead_time_weeks` is the time between ordering and receiving the goods.

    lead_time_demand: what is expected to sell while the order is on its way.
    safety_stock: extra units for weeks that sell more than expected.
    reorder_point: order again when the stock falls to this number.

    Raises ValueError for a service level that is not in SAFETY_FACTORS
    or a lead time that is not positive.
    """
    if service_level not in SAFETY_FACTORS:
        levels = ", ".join(str(level) for level in SAFETY_FACTORS)
        raise ValueError(f"service_level must be one of: {levels}")
    if lead_time_weeks <= 0:
        raise ValueError("lead_time_weeks must be greater than 0")

    lead_time_demand = forecast["forecast"] * lead_time_weeks
    # Good and bad weeks partly cancel out over a longer lead time, so the
    # spread grows with the square root of the lead time, not with the lead time.
    safety_stock = (
        SAFETY_FACTORS[service_level]
        * forecast["demand_std"]
        * np.sqrt(lead_time_weeks)
    )

    result = forecast.assign(
        lead_time_demand=lead_time_demand,
        safety_stock=safety_stock,
        # Round up: half a unit cannot be stocked, and too little is the costly side.
        reorder_point=np.ceil(lead_time_demand + safety_stock).astype("int64"),
    )
    return result[REORDER_COLUMNS]
