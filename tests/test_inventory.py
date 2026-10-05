import pandas as pd
import pytest

from sales_assistant.inventory import REORDER_COLUMNS, reorder_points


def make_forecast(*rows: tuple[str, float, float]) -> pd.DataFrame:
    """Build a forecast table from (stock_code, forecast, demand_std) rows."""
    df = pd.DataFrame(rows, columns=["stock_code", "forecast", "demand_std"])
    return df.assign(weeks_used=8)


def test_lead_time_demand_is_forecast_times_lead_time():
    forecast = make_forecast(("A", 100.0, 0.0))

    result = reorder_points(forecast, lead_time_weeks=2)

    assert list(result.columns) == REORDER_COLUMNS
    assert result.loc[0, "lead_time_demand"] == 200.0


def test_steady_product_needs_no_safety_stock():
    forecast = make_forecast(("A", 100.0, 0.0))  # sells exactly 100 every week

    result = reorder_points(forecast, lead_time_weeks=2)

    assert result.loc[0, "safety_stock"] == 0.0
    assert result.loc[0, "reorder_point"] == 200


def test_safety_stock_grows_with_the_spread_and_the_lead_time():
    forecast = make_forecast(("A", 100.0, 10.0))

    result = reorder_points(forecast, lead_time_weeks=4, service_level=0.95)

    # 1.65 (factor for 95%) * 10 (spread) * 2 (square root of 4 weeks)
    assert result.loc[0, "safety_stock"] == pytest.approx(33.0)
    assert result.loc[0, "reorder_point"] == 433  # 400 + 33


def test_higher_service_level_needs_more_safety_stock():
    forecast = make_forecast(("A", 100.0, 10.0))

    low = reorder_points(forecast, service_level=0.90).loc[0, "safety_stock"]
    high = reorder_points(forecast, service_level=0.99).loc[0, "safety_stock"]

    assert high > low


def test_reorder_point_is_rounded_up():
    forecast = make_forecast(("A", 0.25, 0.0))  # one unit every four weeks

    result = reorder_points(forecast, lead_time_weeks=2)

    assert result.loc[0, "reorder_point"] == 1  # 0.5 units, rounded up


def test_product_without_demand_has_reorder_point_zero():
    forecast = make_forecast(("A", 0.0, 0.0))

    assert reorder_points(forecast).loc[0, "reorder_point"] == 0


def test_unknown_service_level_raises():
    with pytest.raises(ValueError, match="service_level"):
        reorder_points(make_forecast(("A", 1.0, 1.0)), service_level=0.5)


def test_lead_time_must_be_positive():
    with pytest.raises(ValueError, match="lead_time_weeks"):
        reorder_points(make_forecast(("A", 1.0, 1.0)), lead_time_weeks=0)
