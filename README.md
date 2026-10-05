# Sales Decision Assistant

A Streamlit dashboard that turns a raw sales export into answers a small shop can act on:
what sells, when to reorder each product, and which products are losing sales.

Upload one CSV file. The app cleans it, shows the main numbers, forecasts next week's
demand per product, and explains each reorder point in plain language.

![The reorder section: one product with its reorder point, the reasons and its weekly sales](docs/images/reorder.webp)

## What it does

| Section | Question it answers |
|---|---|
| Overview | How much did we sell? Net revenue, units, orders and average order value for any period, with weekly, per-product and per-weekday charts. |
| When to reorder | At which stock level should I order this product again? One number per product, with the reasoning written out and a chart of its recent sales. |
| Products with falling sales | Which products sold at least 30% less in the last 4 weeks than in the 4 weeks before? |
| Data cleaning | How many rows were removed from my file, and why? |

![The overview: net revenue per week, top 10 products and revenue by day of the week](docs/images/overview.webp)

## Results on the demo data

The demo data is the [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
dataset: two years of orders from a UK online gift wholesaler.

| Step | Result |
|---|---|
| Cleaning | 1,044,848 rows in, 23,498 removed, 1,021,350 kept |
| Daily table | 4,746 products, 2.9 million product-days, 82% of them without a sale |
| Forecast error (WAPE), "same as last week" | 0.738 |
| Forecast error (WAPE), average of the last 8 weeks | 0.633 |
| Products with falling sales | 506 |

The forecast is a baseline on purpose. Its job is to set the bar: a more complex model
is only worth adding if it beats 0.633 in the same backtest.

## How it works

```
CSV file
  -> loader.py      check columns and types
  -> cleaning.py    remove rows that are not customer demand, and report why
  -> daily.py       one row per product and day, days without sales filled with 0
  -> forecast.py    weekly demand, moving average forecast, backtest
  -> inventory.py   reorder point = demand during lead time + safety stock
  -> alerts.py      products with falling sales
  -> app.py         shows the results; it contains no calculations of its own
```

All calculations live in `src/sales_assistant/` and are covered by tests. `app.py` only
calls them and draws the page, so the interface can be replaced without touching the logic.

Some decisions that are easy to get wrong:

- **Cancellations are kept as negative rows.** An order and its cancellation add up to
  zero. Removing only the cancellation would count orders that never happened.
- **Days without sales are real zeros.** Without them, the average demand of a product
  that sells twice a week looks more than twice as high as it is.
- **The backtest never sees the week it predicts.** A test fails if it does.
- **The forecast is weekly, not daily.** The shop is closed on Saturdays, and most
  products do not sell on most days.

The reasons behind every cleaning rule are in [docs/data_schema.md](docs/data_schema.md).

## Run it

Requires Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
streamlit run app.py
```

Then upload a CSV file that follows the input template.

### Input template

| Column | Required | Meaning |
|---|---|---|
| `invoice` | Yes | Order number. A number that starts with `C` is a cancellation. |
| `stock_code` | Yes | Product code. |
| `quantity` | Yes | Units sold. Negative for a cancellation. |
| `invoice_date` | Yes | Date and time of the order, in ISO format (`2011-12-09 12:50:00`). |
| `price` | Yes | Price of one unit. |
| `description` | No | Product name, shown next to the code. |
| `customer_id` | No | Not used yet. |

### Demo data

The dataset is not stored in this repository. To create the demo file:

1. Download `online_retail_II.xlsx` from the link above into `data/raw/`.
2. Run `notebooks/01_first_look.ipynb`. It writes `data/processed/online_retail.parquet`.
3. Run `python scripts/prepare_demo_data.py`. It writes `data/processed/demo_sales.csv`.

## Tests

```bash
pytest
ruff check .
```

82 tests. Each cleaning rule, the zero filling, the KPIs, the forecast, the backtest,
the reorder points and the falling sales rule are tested with small hand-made tables,
so the expected result of every test can be checked by hand.

## Known limits

- **No seasons.** The forecast is the average of the last 8 weeks. A product that sells
  only before Christmas still gets a high reorder point in December.
- **The forecast reacts late.** In the backtest, which covers the weeks before Christmas,
  the forecasts were 6.7% below real sales in total.
- **Safety stock is often too small.** The formula assumes that weekly demand varies
  evenly around the average. Many products here sell nothing for weeks and then a lot.
  In a one-off check on past weeks, a 95% service level covered the real demand in
  about 83% of cases.
- **Stock on hand is not known.** The app shows the reorder point; comparing it with the
  current stock is left to the user.
- **One file format.** The CSV must follow the input template. There is no column mapping.

## Project structure

```
app.py                    Streamlit page
src/sales_assistant/      loader, cleaning, daily, kpis, charts, forecast, inventory, alerts
tests/                    one test file per module
docs/data_schema.md       dataset description and cleaning decisions
notebooks/                first look at the raw data
scripts/                  converts the raw dataset to the input template
```

## Data source

[Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen,
UCI Machine Learning Repository, DOI [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D).
Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
