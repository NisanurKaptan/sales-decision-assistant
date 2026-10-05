"""Streamlit dashboard for the Sales Decision Assistant.

Run from the project root:

    streamlit run app.py
"""

import streamlit as st

from sales_assistant.cleaning import clean_sales
from sales_assistant.kpis import sales_between, sales_kpis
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

st.header("Overview")

first_day = clean["invoice_date"].min().date()
last_day = clean["invoice_date"].max().date()
period = st.date_input(
    "Period",
    value=(first_day, last_day),
    min_value=first_day,
    max_value=last_day,
)
# While the user is choosing, the widget returns only the start day.
if len(period) != 2:
    st.info("Choose the last day of the period.")
    st.stop()

kpis = sales_kpis(sales_between(clean, period[0], period[1]))

col_revenue, col_units, col_orders, col_average = st.columns(4)
col_revenue.metric("Net revenue", f"{kpis['revenue']:,.2f}")
col_units.metric("Units sold", f"{kpis['units']:,}")
col_orders.metric("Orders", f"{kpis['orders']:,}")
col_average.metric("Average order value", f"{kpis['average_order_value']:,.2f}")
st.caption("Cancellations are subtracted from revenue and units.")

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
