"""Baseline demand forecast per product, and a backtest that measures it.

The forecast is deliberately simple: next week will look like the average
of the last weeks. A more complex model is only worth it if it beats this.
"""

import pandas as pd

WEEKLY_COLUMNS = ["stock_code", "week", "quantity"]


def weekly_sku_sales(daily: pd.DataFrame) -> pd.DataFrame:
    """Sum the table returned by daily_sku_sales() per product and week.

    A week runs from Monday to Sunday and is labelled by its Monday.
    The last week is dropped if the data ends before its Sunday, because
    half a week looks like a drop in demand. A negative week (more
    cancellations than sales) becomes 0, because demand cannot be negative.
    """
    if daily.empty:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)

    # Monday of the week that each day belongs to.
    week = daily["date"] - pd.to_timedelta(daily["date"].dt.dayofweek, unit="D")
    weekly = (
        daily.assign(week=week)
        .groupby(["stock_code", "week"], as_index=False)["quantity"]
        .sum()
    )

    last_day = daily["date"].max()
    week_is_complete = weekly["week"] + pd.Timedelta(days=6) <= last_day
    weekly = weekly[week_is_complete].reset_index(drop=True)

    weekly["quantity"] = weekly["quantity"].clip(lower=0).astype("float64")
    return weekly[WEEKLY_COLUMNS]


def moving_average_forecast(weekly: pd.DataFrame, window: int = 8) -> pd.DataFrame:
    """Forecast next week's quantity as the average of the last `window` weeks.

    Returns one row per product: stock_code, forecast, demand_std and
    weeks_used. demand_std is the standard deviation of the same weeks: it
    shows how much the weekly demand moves around the forecast. It is 0 for
    a product with one week, because one value has no spread.
    A new product has fewer weeks than `window`; it uses the weeks it has,
    and weeks_used shows how little the forecast is based on.
    """
    wide = _one_column_per_product(weekly)
    recent = wide.tail(window)
    return pd.DataFrame(
        {
            "stock_code": wide.columns,
            "forecast": recent.mean().to_numpy(),
            "demand_std": recent.std().fillna(0.0).to_numpy(),
            "weeks_used": recent.count().to_numpy(),
        }
    )


def backtest(
    weekly: pd.DataFrame, window: int = 8, test_weeks: int = 8
) -> pd.DataFrame:
    """Forecast each of the last `test_weeks` weeks without looking at them.

    For every test week, only the weeks before it are used. The result has
    one row per product and test week: stock_code, week, actual and forecast.
    A product that first sells in a test week has no history, so it is skipped.

    Raises ValueError if there are not more weeks than `test_weeks`, because
    the first test week needs at least one week before it.
    """
    wide = _one_column_per_product(weekly)
    if len(wide) <= test_weeks:
        raise ValueError(
            f"backtest needs more than {test_weeks} weeks, but there are {len(wide)}"
        )
    results = []
    for position in range(len(wide) - test_weeks, len(wide)):
        history = wide.iloc[:position]  # stops before the test week
        results.append(
            pd.DataFrame(
                {
                    "stock_code": wide.columns,
                    "week": wide.index[position],
                    "actual": wide.iloc[position].to_numpy(),
                    "forecast": history.tail(window).mean().to_numpy(),
                }
            )
        )
    result = pd.concat(results, ignore_index=True)
    return result.dropna(subset=["actual", "forecast"]).reset_index(drop=True)


def wape(actual: pd.Series, forecast: pd.Series) -> float:
    """Return the total absolute error divided by the total actual quantity.

    0.25 means the forecasts were wrong by 25% of what was really sold.
    Unlike the error per row in percent (MAPE), this still works when
    single weeks have 0 sales. It is not defined (NaN) if nothing was sold.
    """
    total = actual.sum()
    if total == 0:
        return float("nan")
    return float((actual - forecast).abs().sum() / total)


def _one_column_per_product(weekly: pd.DataFrame) -> pd.DataFrame:
    """Return a table with one row per week and one column per product.

    A product has no value (NaN) in the weeks before its first sale.
    """
    return weekly.pivot(index="week", columns="stock_code", values="quantity")
