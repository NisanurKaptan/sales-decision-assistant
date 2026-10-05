"""Find products whose sales are falling."""

import pandas as pd

FALLING_COLUMNS = ["stock_code", "previous", "recent", "change", "units_lost"]


def falling_sales(
    weekly: pd.DataFrame,
    weeks: int = 4,
    threshold: float = 0.30,
    min_units: float = 20,
) -> pd.DataFrame:
    """Compare the last `weeks` weeks of each product with the `weeks` before.

    `weekly` is the table returned by weekly_sku_sales(). A product is
    returned if its units fell by `threshold` (0.30 is 30%) or more.

    previous: units sold in the earlier period.
    recent: units sold in the last period.
    change: -0.45 means 45% fewer units.
    units_lost: previous minus recent. The table is sorted by it, because
    losing 4,000 units matters more than losing 4.

    Two kinds of products are left out:
    - products that did not exist for both periods, because half a period
      looks like a change in sales;
    - products with fewer than `min_units` in the earlier period, because
      going from 2 units to 1 is -50% but means nothing.
    """
    wide = weekly.pivot(index="week", columns="stock_code", values="quantity")
    if len(wide) < 2 * weeks:
        return pd.DataFrame(columns=FALLING_COLUMNS)

    # min_count: the sum is empty (NaN) unless the product has every week.
    previous = wide.iloc[-2 * weeks : -weeks].sum(min_count=weeks)
    recent = wide.iloc[-weeks:].sum(min_count=weeks)

    result = pd.DataFrame({"previous": previous, "recent": recent}).dropna()
    result = result[result["previous"] >= min_units]
    result["change"] = (result["recent"] - result["previous"]) / result["previous"]
    result["units_lost"] = result["previous"] - result["recent"]

    result = result[result["change"] <= -threshold]
    result = result.sort_values("units_lost", ascending=False)
    return result.rename_axis("stock_code").reset_index()[FALLING_COLUMNS]
