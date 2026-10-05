import pandas as pd
import pytest

from sales_assistant.alerts import FALLING_COLUMNS, falling_sales


def make_weekly(**products: list[float]) -> pd.DataFrame:
    """Build a weekly table. make_weekly(A=[1, 2]) is product A with two weeks.

    None means that the product did not exist in that week.
    """
    rows = []
    for stock_code, quantities in products.items():
        weeks = pd.date_range("2009-11-30", periods=len(quantities), freq="7D")
        for week, quantity in zip(weeks, quantities):
            if quantity is not None:
                rows.append((stock_code, week, float(quantity)))
    return pd.DataFrame(rows, columns=["stock_code", "week", "quantity"])


def test_a_product_that_lost_half_of_its_sales_is_found():
    weekly = make_weekly(A=[50, 50, 25, 25])  # 100 units, then 50 units

    result = falling_sales(weekly, weeks=2)

    assert list(result.columns) == FALLING_COLUMNS
    assert result.loc[0, "stock_code"] == "A"
    assert result.loc[0, "previous"] == 100.0
    assert result.loc[0, "recent"] == 50.0
    assert result.loc[0, "change"] == pytest.approx(-0.5)
    assert result.loc[0, "units_lost"] == 50.0


def test_a_small_drop_is_not_reported():
    weekly = make_weekly(A=[50, 50, 40, 40])  # -20%, less than the 30% threshold

    assert falling_sales(weekly, weeks=2).empty


def test_a_drop_of_exactly_the_threshold_is_reported():
    weekly = make_weekly(A=[50, 50, 35, 35])  # 100 units, then 70 units

    assert len(falling_sales(weekly, weeks=2, threshold=0.30)) == 1


def test_growing_sales_are_not_reported():
    weekly = make_weekly(A=[50, 50, 90, 90])

    assert falling_sales(weekly, weeks=2).empty


def test_only_the_last_two_periods_are_compared():
    # The 900 is older than both periods, so it must not count as "previous".
    weekly = make_weekly(A=[900, 50, 50, 45, 45])

    assert falling_sales(weekly, weeks=2).empty


def test_a_product_that_is_too_new_is_left_out():
    # NEW has only 3 of the 4 weeks. Its first period looks small: 0 + 60.
    weekly = make_weekly(OLD=[50, 50, 50, 50], NEW=[None, 60, 10, 10])

    assert falling_sales(weekly, weeks=2).empty


def test_a_product_with_very_few_units_is_left_out():
    weekly = make_weekly(A=[1, 1, 1, 0])  # 2 units, then 1 unit: -50%

    assert falling_sales(weekly, weeks=2, min_units=20).empty


def test_the_biggest_loss_in_units_comes_first():
    weekly = make_weekly(
        SMALL=[20, 20, 2, 2],  # -90%, 36 units lost
        BIG=[500, 500, 300, 300],  # -40%, 400 units lost
    )

    result = falling_sales(weekly, weeks=2)

    assert result["stock_code"].tolist() == ["BIG", "SMALL"]


def test_too_few_weeks_in_the_data_give_no_result():
    weekly = make_weekly(A=[50, 50, 10])  # 3 weeks, but 2 periods of 2 are needed

    result = falling_sales(weekly, weeks=2)

    assert list(result.columns) == FALLING_COLUMNS
    assert result.empty
