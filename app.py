"""Streamlit dashboard for the Sales Decision Assistant.

Run from the project root:

    streamlit run app.py
"""

import altair as alt
import pandas as pd
import streamlit as st

from sales_assistant.charts import top_products, weekday_revenue, weekly_revenue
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


def revenue_line_chart(weekly: pd.DataFrame) -> alt.LayerChart:
    """Draw weekly revenue as a line that zooms only after a click.

    Without this, the mouse wheel zooms the chart while the user only wants
    to scroll down the page.
    """
    # True after a click on the chart, False again after a double click.
    is_active = "length(data('active_store')) > 0"
    active = alt.selection_point(
        name="active", on="click", nearest=True, fields=["week"], clear="dblclick"
    )
    # The part in [ ] is a condition: the wheel and the drag are ignored
    # until the chart is active. A double click also resets the zoom.
    zoom = alt.selection_interval(
        bind="scales",
        encodings=["x"],
        zoom=f"wheel![{is_active}]",
        translate=f"[pointerdown[{is_active}], window:pointerup] > window:pointermove!",
    )

    base = alt.Chart(weekly).encode(
        x=alt.X("week:T", title="Week (starts on Monday)"),
        y=alt.Y("revenue:Q", title="Net revenue"),
    )
    # The points catch the click and show the tooltip. They are hidden when
    # there are many weeks, and visible when a line would be too short to see.
    points = base.mark_point(
        size=200, filled=True, opacity=1 if len(weekly) <= 12 else 0
    ).encode(
        tooltip=[
            alt.Tooltip("week:T", title="Week of"),
            alt.Tooltip("revenue:Q", title="Net revenue", format=",.2f"),
        ]
    )
    return alt.layer(base.mark_line(), points.add_params(active)).add_params(zoom)


def revenue_bar_chart(table: pd.DataFrame, category: str) -> alt.Chart:
    """Draw horizontal revenue bars in the order of the table, without zoom."""
    return (
        alt.Chart(table)
        .mark_bar()
        .encode(
            x=alt.X("revenue:Q", title="Net revenue"),
            y=alt.Y(
                f"{category}:N",
                sort=None,  # keep the order of the table
                title=None,
                axis=alt.Axis(labelLimit=400),  # do not cut long product names
            ),
            tooltip=[
                alt.Tooltip(f"{category}:N"),
                alt.Tooltip("revenue:Q", title="Net revenue", format=",.2f"),
            ],
        )
    )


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

selected = sales_between(clean, period[0], period[1])
kpis = sales_kpis(selected)

col_revenue, col_units, col_orders, col_average = st.columns(4)
col_revenue.metric("Net revenue", f"{kpis['revenue']:,.2f}")
col_units.metric("Units sold", f"{kpis['units']:,}")
col_orders.metric("Orders", f"{kpis['orders']:,}")
col_average.metric("Average order value", f"{kpis['average_order_value']:,.2f}")
st.caption("Cancellations are subtracted from revenue and units.")

if selected.empty:
    st.info("There are no sales in this period.")
else:
    st.subheader("Net revenue per week")
    st.altair_chart(revenue_line_chart(weekly_revenue(selected)))
    st.caption(
        "Click the chart to zoom with the mouse wheel and to drag it. "
        "Double-click to reset."
    )

    col_products, col_weekdays = st.columns(2)
    with col_products:
        st.subheader("Top 10 products by net revenue")
        st.altair_chart(revenue_bar_chart(top_products(selected), "product"))
    with col_weekdays:
        st.subheader("Net revenue by day of the week")
        st.altair_chart(revenue_bar_chart(weekday_revenue(selected), "weekday"))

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
