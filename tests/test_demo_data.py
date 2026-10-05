import pandas as pd

from sales_assistant.demo_data import online_retail_to_template
from sales_assistant.loader import TEMPLATE_COLUMNS


def test_converts_columns_and_customer_ids():
    raw = pd.DataFrame(
        {
            "Invoice": ["489434", "489435"],
            "StockCode": ["85048", "85123A"],
            "Description": ["GLASS BALL", "HEART HOLDER"],
            "Quantity": [12, 6],
            "InvoiceDate": pd.to_datetime(["2009-12-01 07:45", "2009-12-01 07:46"]),
            "Price": [6.95, 2.55],
            "Customer ID": [13085.0, None],
            "Country": ["United Kingdom", "France"],
        }
    )

    df = online_retail_to_template(raw)

    assert list(df.columns) == TEMPLATE_COLUMNS  # "Country" is dropped
    assert df.loc[0, "customer_id"] == "13085"  # not "13085.0"
    assert pd.isna(df.loc[1, "customer_id"])
    assert len(df) == 2  # no rows removed
