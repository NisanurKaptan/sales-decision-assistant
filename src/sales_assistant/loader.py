"""Load a sales CSV file that follows the app input template.

The template is described in docs/data_schema.md ("App Input Template").
Loading checks structure only: required columns and value types.
Missing values and invalid rows are handled later by the cleaning step.
"""

import pandas as pd

REQUIRED_COLUMNS = ["invoice", "stock_code", "quantity", "invoice_date", "price"]
OPTIONAL_COLUMNS = ["description", "customer_id"]
TEMPLATE_COLUMNS = [
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
]


def load_sales(source) -> pd.DataFrame:
    """Read a sales CSV and return it with template columns and types.

    `source` can be a file path or a file-like object (for example a Streamlit upload).

    Raises ValueError if a required column is missing or if a value
    cannot be converted to the column type.
    """
    # Read every column as text first, so that IDs keep leading zeros
    # and we decide ourselves how each column is converted.
    df = pd.read_csv(source, dtype=str)

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    # Keep only template columns, in template order. Extra columns are dropped
    # and missing optional columns are added as empty columns.
    df = df.reindex(columns=TEMPLATE_COLUMNS)
    for column in OPTIONAL_COLUMNS:
        df[column] = df[column].astype("str")

    dates = pd.to_datetime(df["invoice_date"], format="ISO8601", errors="coerce")
    _raise_if_invalid(df["invoice_date"], dates, "invoice_date")
    df["invoice_date"] = dates

    quantities = pd.to_numeric(df["quantity"], errors="coerce")
    quantities = quantities.where(quantities % 1 == 0)  # 1.5 units is not valid
    _raise_if_invalid(df["quantity"], quantities, "quantity")
    df["quantity"] = quantities.astype("Int64")

    prices = pd.to_numeric(df["price"], errors="coerce")
    _raise_if_invalid(df["price"], prices, "price")
    df["price"] = prices.astype("float64")

    return df


def _raise_if_invalid(original: pd.Series, converted: pd.Series, column: str) -> None:
    """Raise ValueError if a non-empty value could not be converted.

    Empty values are allowed here; the cleaning step decides what to do with them.
    """
    invalid = original.notna() & converted.isna()
    if invalid.any():
        examples = original[invalid].unique()[:3].tolist()
        raise ValueError(
            f"Column '{column}' has {invalid.sum()} invalid value(s), "
            f"for example: {examples}"
        )
