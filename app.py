"""Streamlit dashboard for the Sales Decision Assistant.

Run from the project root:

    streamlit run app.py
"""

import altair as alt
import pandas as pd
import streamlit as st

from sales_assistant.alerts import falling_sales
from sales_assistant.charts import top_products, weekday_revenue, weekly_revenue
from sales_assistant.cleaning import clean_sales
from sales_assistant.daily import daily_sku_sales
from sales_assistant.forecast import (
    backtest,
    moving_average_forecast,
    wape,
    weekly_sku_sales,
)
from sales_assistant.inventory import reorder_points, sales_pattern, search_products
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

FORECAST_WEEKS = 8  # the forecast is the average of this many weeks
BACKTEST_WEEKS = 8  # the forecast is checked on this many past weeks
FALLING_WEEKS = 4  # the last 4 weeks are compared with the 4 weeks before
FALLING_THRESHOLD = 0.30  # a product is listed if it lost 30% or more

# Service levels of reorder_points() in words that need no statistics.
CAUTION_LABELS = {0.90: "Lean stock", 0.95: "Balanced", 0.99: "Extra safe"}

# One sentence per sales pattern, used to explain the buffer of a product.
PATTERN_SENTENCES = {
    "Steady": "Its sales are about the same every week.",
    "Variable": "Its sales change from week to week.",
    "Irregular": "Its sales are irregular: some weeks a lot, some weeks nothing.",
    "New": "It is new, so there are only a few weeks of data.",
}


@st.cache_data(show_spinner="Reading and cleaning the file...")
def prepare_sales(file):
    """Load and clean an uploaded file, and sum it per product and week.

    Streamlit runs this whole script again after every click. The cache keeps
    the result, so the same file is read and cleaned only once.
    """
    clean, report = clean_sales(load_sales(file))
    weekly = weekly_sku_sales(daily_sku_sales(clean))
    return clean, report, weekly


def revenue_line_chart(weekly: pd.DataFrame) -> alt.LayerChart:
    """Draw weekly revenue as a line, without zoom.

    Without zoom, the mouse wheel always scrolls the page.
    """
    base = alt.Chart(weekly).encode(
        x=alt.X("week:T", title="Week (starts on Monday)"),
        y=alt.Y("revenue:Q", title="Net revenue"),
    )
    # The points show the tooltip. They are hidden when there are many weeks,
    # and visible when a line would be too short to see.
    points = base.mark_point(
        size=200, filled=True, opacity=1 if len(weekly) <= 12 else 0
    ).encode(
        tooltip=[
            alt.Tooltip("week:T", title="Week of"),
            alt.Tooltip("revenue:Q", title="Net revenue", format=",.2f"),
        ]
    )
    return alt.layer(base.mark_line(), points)


def product_weeks_chart(product_weeks: pd.DataFrame, forecast: float) -> alt.LayerChart:
    """Draw the weekly units of one product with its forecast as a dashed line."""
    bars = (
        alt.Chart(product_weeks)
        .mark_bar()
        .encode(
            x=alt.X("week:T", title="Week (starts on Monday)"),
            y=alt.Y("quantity:Q", title="Units sold"),
            tooltip=[
                alt.Tooltip("week:T", title="Week of"),
                alt.Tooltip("quantity:Q", title="Units sold", format=",.0f"),
            ],
        )
    )
    expected = (
        alt.Chart(pd.DataFrame({"forecast": [forecast]}))
        .mark_rule(strokeDash=[6, 4], strokeWidth=2)
        .encode(y="forecast:Q")
    )
    return alt.layer(bars, expected).properties(height=260)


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


@st.fragment
def product_list(reorder: pd.DataFrame, weeks_used: int) -> None:
    """Show the searchable list of all products.

    A fragment runs again on its own: typing in the search box updates only
    this list, and the rest of the page is not calculated again.
    """
    st.subheader("All products")
    search_text = st.text_input(
        "Search by product name or stock code",
        placeholder="Enter product name or stock code",
        type="search",  # shows a button that clears the text
        live=True,  # search while typing, without pressing Enter
    )
    show_all = st.checkbox(
        f"Also show products without sales in the last {weeks_used} weeks"
    )
    active = reorder[reorder["forecast"] > 0]
    listed = search_products(reorder if show_all else active, search_text)
    if search_text.strip():
        found = (
            "1 product matches"
            if len(listed) == 1
            else f"{len(listed):,} products match"
        )
        st.caption(f'{found} "{search_text.strip()}".')
    st.dataframe(
        listed,
        hide_index=True,
        column_order=[
            "stock_code",
            "description",
            "forecast",
            "reorder_point",
            "pattern",
        ],
        column_config={
            "stock_code": st.column_config.TextColumn("Stock code"),
            "description": st.column_config.TextColumn("Product"),
            "forecast": st.column_config.NumberColumn(
                "Sells per week",
                format="%,.1f",
                help=f"Average units sold per week in the last {weeks_used} weeks.",
            ),
            "reorder_point": st.column_config.NumberColumn(
                "Order again at",
                format="%,d",
                help="Place a new order when your stock falls to this many units.",
            ),
            "pattern": st.column_config.TextColumn(
                "Sales pattern",
                help=(
                    "Steady: about the same every week. Variable: changes "
                    "from week to week. Irregular: some weeks a lot, some "
                    "weeks nothing; the number is less reliable. New: too "
                    "few weeks of data."
                ),
            ),
        },
    )
    st.download_button(
        "Download this list with all details (CSV)",
        data=listed.to_csv(index=False),
        file_name="reorder_points.csv",
        mime="text/csv",
    )


st.set_page_config(page_title="Sales Decision Assistant", layout="wide")
st.title("Sales Decision Assistant")

uploaded_file = st.file_uploader("Upload a sales CSV file", type="csv")

if uploaded_file is None:
    st.info("Upload a CSV file that follows the input template to start.")
    st.stop()

try:
    clean, report, weekly = prepare_sales(uploaded_file)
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

    col_products, col_weekdays = st.columns(2)
    with col_products:
        st.subheader("Top 10 products by net revenue")
        st.altair_chart(revenue_bar_chart(top_products(selected), "product"))
    with col_weekdays:
        st.subheader("Net revenue by day of the week")
        st.altair_chart(revenue_bar_chart(weekday_revenue(selected), "weekday"))

# One description per stock code, to show a name next to every code.
# Descriptions in exported files often end with spaces: "HARMONICA IN BOX ".
product_names = clean.groupby("stock_code")["description"].first().str.strip()

st.header("When to reorder")

weeks_in_data = weekly["week"].nunique()
if weeks_in_data == 0:
    st.info("This part needs at least one complete week (Monday to Sunday) of sales.")
else:
    weeks_used = min(FORECAST_WEEKS, weeks_in_data)
    st.write(
        "For each product, this shows the stock level at which you should place "
        f"a new order. It is based on the last {weeks_used} complete weeks of "
        f"sales in the file (up to the week of {weekly['week'].max():%d %B %Y}). "
        "The period chosen above does not change it."
    )

    col_lead_time, col_caution = st.columns(2)
    lead_time_weeks = col_lead_time.number_input(
        "How many weeks does a delivery take?",
        min_value=1,
        max_value=26,
        value=2,
        help="The time between placing an order and having the goods in stock.",
    )
    service_level = col_caution.radio(
        "How careful do you want to be?",
        options=list(CAUTION_LABELS),
        index=1,
        format_func=CAUTION_LABELS.get,
        horizontal=True,
        help=(
            "More careful means a bigger buffer: you run out of stock less "
            "often, but you keep more stock."
        ),
    )

    forecast = moving_average_forecast(weekly, window=FORECAST_WEEKS)
    reorder = reorder_points(forecast, lead_time_weeks, service_level).assign(
        pattern=sales_pattern(forecast),
        description=forecast["stock_code"].map(product_names),
    )
    reorder = reorder.sort_values("reorder_point", ascending=False)
    active = reorder[reorder["forecast"] > 0]

    if active.empty:
        st.info(f"No product was sold in the last {weeks_used} weeks.")
    else:
        st.subheader("Look at one product")
        product = st.selectbox(
            "Product (type to search)",
            options=active.index,
            format_func=lambda row: (
                f"{active.loc[row, 'stock_code']} {active.loc[row, 'description']}"
            ),
        )
        chosen = active.loc[product]

        col_answer, col_chart = st.columns(2)
        with col_answer:
            st.metric(
                "Order again when your stock falls to",
                f"{chosen['reorder_point']:,} units",
            )
            st.markdown(
                f"- It sells about **{chosen['forecast']:,.0f} units per week** "
                f"(average of the last {chosen['weeks_used']} weeks).\n"
                f"- A delivery takes {lead_time_weeks} weeks. In that time you "
                f"sell about **{chosen['lead_time_demand']:,.0f} units**.\n"
                f"- {PATTERN_SENTENCES[chosen['pattern']]} That is why "
                f"**{chosen['safety_stock']:,.0f} extra units** are added as a "
                "buffer."
            )
        with col_chart:
            product_weeks = weekly[weekly["stock_code"] == chosen["stock_code"]]
            st.altair_chart(
                product_weeks_chart(product_weeks.tail(26), chosen["forecast"])
            )
            st.caption(
                "Units sold per week in the last 26 weeks. The dashed line is "
                "the expected sales per week."
            )

        product_list(reorder, weeks_used)

    with st.expander("How reliable are these numbers?"):
        if weeks_in_data > BACKTEST_WEEKS:
            tested = backtest(weekly, window=FORECAST_WEEKS, test_weeks=BACKTEST_WEEKS)
            naive = backtest(weekly, window=1, test_weeks=BACKTEST_WEEKS)
            error = wape(tested["actual"], tested["forecast"])
            naive_error = wape(naive["actual"], naive["forecast"])
            st.write(
                f"We tested the method on the last {BACKTEST_WEEKS} weeks: each "
                "week was predicted with only the weeks before it, and then "
                "compared with what was really sold."
            )
            col_error, col_naive = st.columns(2)
            col_error.metric("Error of this method", f"{error:.0%}")
            col_naive.metric(
                'Error of guessing "same as last week"', f"{naive_error:.0%}"
            )
            st.write(
                f"An error of {error:.0%} means: for every 100 units sold, the "
                f"predictions for single products were off by about "
                f"{error * 100:.0f} units in total. Sales of one product in one "
                "week are hard to predict, so use the numbers as a guide, not "
                "as a promise."
            )
        else:
            st.write(
                f"The file has too few weeks to test the method. A test needs "
                f"more than {BACKTEST_WEEKS} complete weeks."
            )
        st.markdown(
            "Known limits:\n"
            "- The method does not know seasons. A product that sells only "
            "before Christmas still gets a high number in December.\n"
            "- The buffer is often too small for products with an irregular "
            "sales pattern.\n"
            "- A product marked as new has too few weeks of data."
        )

st.header("Products with falling sales")

falling = falling_sales(weekly, weeks=FALLING_WEEKS, threshold=FALLING_THRESHOLD)
falling = falling.assign(description=falling["stock_code"].map(product_names))

st.write(
    f"These products sold at least {FALLING_THRESHOLD:.0%} fewer units in the "
    f"last {FALLING_WEEKS} weeks than in the {FALLING_WEEKS} weeks before. "
    "The products that lost the most units come first."
)
if weeks_in_data < 2 * FALLING_WEEKS:
    st.info(
        f"This part needs at least {2 * FALLING_WEEKS} complete weeks of sales. "
        f"The file has {weeks_in_data}."
    )
elif falling.empty:
    st.success("No product lost that much. Nothing to check here.")
else:
    st.metric("Products to check", f"{len(falling):,}")
    for row in falling.head(3).itertuples():
        st.markdown(
            f"- **{row.stock_code} {row.description}** sold "
            f"**{-row.change:.0%} less**: {row.previous:,.0f} units before, "
            f"{row.recent:,.0f} units in the last {FALLING_WEEKS} weeks."
        )
    st.dataframe(
        falling,
        hide_index=True,
        column_order=["stock_code", "description", "previous", "recent", "change"],
        column_config={
            "stock_code": st.column_config.TextColumn("Stock code"),
            "description": st.column_config.TextColumn("Product"),
            "previous": st.column_config.NumberColumn(
                f"Units, {FALLING_WEEKS} weeks before", format="%,d"
            ),
            "recent": st.column_config.NumberColumn(
                f"Units, last {FALLING_WEEKS} weeks", format="%,d"
            ),
            "change": st.column_config.NumberColumn("Change", format="percent"),
        },
    )
    st.caption(
        "A drop is not always a problem: a seasonal product falls after its "
        "season, and a product that was out of stock could not be sold. "
        "Products with fewer than 20 units in the earlier weeks, and products "
        f"that are newer than {2 * FALLING_WEEKS} weeks, are not listed."
    )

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
