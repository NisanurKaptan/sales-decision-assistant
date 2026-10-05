"""Streamlit dashboard for the Sales Decision Assistant.

Run from the project root:

    streamlit run app.py
"""

import streamlit as st

from sales_assistant.cleaning import clean_sales
from sales_assistant.loader import load_sales

# Report keys from clean_sales() and the text shown for each of them.
REMOVAL_LABELS = {
    "missing_required": "Missing required value",
    "non_product_code": "Not a product (postage, fees, manual entries)",
    "stock_adjustment": "Stock adjustment (negative quantity, not a cancellation)",
    "non_positive_price": "Price is zero or negative",
    "duplicate": "Duplicate row",
}


@st.cache_data(show_spinner="Reading and cleaning the file...")
def prepare_sales(file):
    """Load and clean an uploaded file.

    Streamlit runs this whole script again after every click. The cache keeps
    the result, so the same file is read and cleaned only once.
    """
    return clean_sales(load_sales(file))


st.set_page_config(page_title="Sales Decision Assistant", layout="wide")
st.title("Sales Decision Assistant")

uploaded_file = st.file_uploader("Upload a sales CSV file", type="csv")

if uploaded_file is None:
    st.info("Upload a CSV file that follows the input template to start.")
    st.stop()

try:
    clean, report = prepare_sales(uploaded_file)
except ValueError as error:
    # load_sales() explains which column or value is wrong.
    st.error(f"This file does not follow the input template. {error}")
    st.stop()

st.header("Data cleaning")

rows_removed = report["rows_in"] - report["rows_out"]
col_in, col_removed, col_out = st.columns(3)
col_in.metric("Rows in file", f"{report['rows_in']:,}")
col_removed.metric("Rows removed", f"{rows_removed:,}")
col_out.metric("Rows kept", f"{report['rows_out']:,}")

st.subheader("Why rows were removed")
st.dataframe(
    {
        "Reason": list(REMOVAL_LABELS.values()),
        "Rows": [f"{report[key]:,}" for key in REMOVAL_LABELS],
    },
    hide_index=True,
)
st.caption(
    f"Kept on purpose: {report['cancellations_kept']:,} cancellation rows "
    f"(negative quantity) and {report['missing_customer_id_kept']:,} rows "
    "without a customer ID."
)

st.subheader("Cleaned data (first 100 rows)")
st.dataframe(clean.head(100), hide_index=True)
