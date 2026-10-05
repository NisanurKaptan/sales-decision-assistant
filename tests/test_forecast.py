import math

import pandas as pd
import pytest

from sales_assistant.forecast import (
    WEEKLY_COLUMNS,
    backtest,
    moving_average_forecast,
    wape,
    weekly_sku_sales,
)


def make_daily(quantities: list[int], start: str = "2009-11-30") -> pd.DataFrame:
    """Build a daily table for product "A": one row per day from `start`.

    2009-11-30 is a Monday, so 7 quantities are exactly one week.
    """
    return pd.DataFrame(
        {
            "stock_code": "A",
            "date": pd.date_range(start, periods=len(quantities)),
            "quantity": pd.array(quantities, dtype="Int64"),
            "revenue": 0.0,
        }
    )


def make_weekly(**products: list[float]) -> pd.DataFrame:
    """Build a weekly table. make_weekly(A=[1, 2]) is product A with two weeks."""
    rows = []
    for stock_code, quantities in products.items():
        weeks = pd.date_range("2009-11-30", periods=len(quantities), freq="7D")
        for week, quantity in zip(weeks, quantities):
            if quantity is not None:  # None: the product did not exist yet
                rows.append((stock_code, week, float(quantity)))
    return pd.DataFrame(rows, columns=WEEKLY_COLUMNS)


def test_weekly_sales_sum_monday_to_sunday():
    daily = make_daily([1, 1, 1, 1, 1, 1, 1] + [2, 2, 2, 2, 2, 2, 2])

    weekly = weekly_sku_sales(daily)

    assert list(weekly.columns) == WEEKLY_COLUMNS
    assert weekly["week"].tolist() == [
        pd.Timestamp("2009-11-30"),
        pd.Timestamp("2009-12-07"),
    ]
    assert weekly["quantity"].tolist() == [7.0, 14.0]


def test_incomplete_last_week_is_dropped():
    daily = make_daily([1, 1, 1, 1, 1, 1, 1] + [5, 5, 5])  # second week: 3 days

    weekly = weekly_sku_sales(daily)

    assert weekly["quantity"].tolist() == [7.0]


def test_negative_week_becomes_zero():
    daily = make_daily([0, 0, 0, 0, 0, 0, -4])  # only a cancellation this week

    weekly = weekly_sku_sales(daily)

    assert weekly["quantity"].tolist() == [0.0]


def test_forecast_is_the_average_of_the_last_weeks():
    weekly = make_weekly(A=[100, 10, 20, 30])

    forecast = moving_average_forecast(weekly, window=3)

    assert forecast["forecast"].tolist() == [20.0]  # (10 + 20 + 30) / 3, not 100
    assert forecast["weeks_used"].tolist() == [3]


def test_demand_std_measures_how_much_the_weeks_differ():
    weekly = make_weekly(STEADY=[20, 20, 20], JUMPY=[0, 20, 40])

    forecast = moving_average_forecast(weekly, window=3).set_index("stock_code")

    assert forecast["forecast"].tolist() == [20.0, 20.0]  # same average
    assert forecast.loc["STEADY", "demand_std"] == 0.0
    assert forecast.loc["JUMPY", "demand_std"] == 20.0


def test_new_product_uses_the_weeks_it_has():
    weekly = make_weekly(OLD=[10, 10, 10, 10], NEW=[None, None, None, 6])

    forecast = moving_average_forecast(weekly, window=3).set_index("stock_code")

    assert forecast.loc["NEW", "forecast"] == 6.0
    assert forecast.loc["NEW", "weeks_used"] == 1
    assert forecast.loc["NEW", "demand_std"] == 0.0  # one week has no spread
    assert forecast.loc["OLD", "weeks_used"] == 3


def test_backtest_does_not_use_the_test_week():
    # If the forecast for the last week could see the 1000, it would not be 10.
    weekly = make_weekly(A=[10, 10, 10, 1000])

    result = backtest(weekly, window=3, test_weeks=1)

    assert result["actual"].tolist() == [1000.0]
    assert result["forecast"].tolist() == [10.0]


def test_backtest_moves_forward_one_week_at_a_time():
    weekly = make_weekly(A=[10, 20, 30, 40])

    result = backtest(weekly, window=2, test_weeks=2)

    assert result["actual"].tolist() == [30.0, 40.0]
    assert result["forecast"].tolist() == [15.0, 25.0]  # (10+20)/2, then (20+30)/2


def test_backtest_skips_a_product_without_history():
    weekly = make_weekly(OLD=[10, 10, 10], NEW=[None, None, 5])

    result = backtest(weekly, window=2, test_weeks=1)

    assert result["stock_code"].tolist() == ["OLD"]


def test_backtest_needs_more_weeks_than_test_weeks():
    weekly = make_weekly(A=[10, 20])

    with pytest.raises(ValueError, match="more than 2 weeks"):
        backtest(weekly, test_weeks=2)


def test_wape_is_total_error_divided_by_total_actual():
    actual = pd.Series([10.0, 0.0, 30.0])
    forecast = pd.Series([12.0, 3.0, 25.0])

    assert wape(actual, forecast) == pytest.approx(0.25)  # (2 + 3 + 5) / 40


def test_wape_is_not_defined_when_nothing_was_sold():
    assert math.isnan(wape(pd.Series([0.0, 0.0]), pd.Series([1.0, 2.0])))
