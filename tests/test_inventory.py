import pandas as pd
import pytest

from sales_assistant.inventory import (
    REORDER_COLUMNS,
    reorder_points,
    sales_pattern,
    search_products,
)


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


def test_sales_pattern_compares_the_spread_with_the_average():
    forecast = make_forecast(
        ("STEADY", 100.0, 20.0),  # spread is 20% of the average
        ("VARIABLE", 100.0, 70.0),
        ("IRREGULAR", 100.0, 150.0),
    )

    assert sales_pattern(forecast).tolist() == ["Steady", "Variable", "Irregular"]


def test_sales_pattern_of_a_product_without_sales():
    forecast = make_forecast(("A", 0.0, 0.0))

    assert sales_pattern(forecast).tolist() == ["No recent sales"]


def test_sales_pattern_of_a_new_product():
    forecast = make_forecast(("A", 100.0, 0.0)).assign(weeks_used=2)

    assert sales_pattern(forecast).tolist() == ["New"]  # too few weeks to say "Steady"


PRODUCTS = pd.DataFrame(
    {
        "stock_code": ["85123A", "22423", "POST1"],
        "description": ["WHITE HANGING HEART", "REGENCY CAKESTAND 3 TIER", None],
    }
)


def test_search_finds_a_part_of_the_description_in_any_case():
    found = search_products(PRODUCTS, "cake")

    assert found["stock_code"].tolist() == ["22423"]


def test_search_finds_a_part_of_the_stock_code():
    found = search_products(PRODUCTS, "85123")

    assert found["stock_code"].tolist() == ["85123A"]


def test_empty_search_returns_all_products():
    assert len(search_products(PRODUCTS, "  ")) == 3


def test_search_without_a_match_returns_no_products():
    assert search_products(PRODUCTS, "umbrella").empty


def test_search_text_is_not_a_pattern():
    # As a pattern, "." would match every character and so every product.
    assert search_products(PRODUCTS, ".").empty
