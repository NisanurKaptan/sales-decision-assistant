"""Convert the Online Retail II demo dataset to the app input template."""

import pandas as pd

from sales_assistant.loader import TEMPLATE_COLUMNS

# Online Retail II column name -> template column name.
# "Country" is not in the template and is dropped.
COLUMN_MAP = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "Customer ID": "customer_id",
}


def online_retail_to_template(raw: pd.DataFrame) -> pd.DataFrame:
    """Rename and convert Online Retail II columns to the app input template.

    Only names and ID formats change. No rows are removed; that is the job of
    the cleaning step.
    """
    df = raw.rename(columns=COLUMN_MAP)[TEMPLATE_COLUMNS].copy()

    # Customer ID is stored as a float (13085.0) because of missing values.
    # Convert it to a whole number first, then to text: "13085".
    df["customer_id"] = df["customer_id"].astype("Int64").astype("str")

    return df
