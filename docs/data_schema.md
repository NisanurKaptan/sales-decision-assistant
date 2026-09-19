# Data Schema: Online Retail II

## Source

- **Dataset:** [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository (DOI: [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D))
- **Creator:** Daqing Chen
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **What it is:** Transactions of a UK-based online retailer that sells gift items. Many customers are wholesalers.
- **Grain:** One row = one product line on an invoice (not one invoice).
- **Period:** 2009-12-01 to 2011-12-09
- **Raw format:** One Excel file with two sheets:

| Sheet | Rows |
|---|---|
| Year 2009-2010 | 525,461 |
| Year 2010-2011 | 541,910 |

## Files

| File | In Git | Rows | Produced by |
|---|---|---|---|
| `data/raw/online_retail_II.xlsx` | No (download from UCI) | 1,067,371 (both sheets) | Manual download |
| `data/processed/online_retail.parquet` | No (generated) | 1,044,848 | `notebooks/01_first_look.ipynb` |

The Parquet file is the raw data with two changes only:

1. The sheet overlap (2010-12-01 to 2010-12-09) is taken from the second sheet only. This removes 22,523 duplicated rows: 1,067,371 - 22,523 = 1,044,848.
2. `Invoice`, `StockCode` and `Description` are stored as strings.

No other cleaning has been applied yet. Reading the Parquet file takes about 0.1 s, compared with about 21 s for the Excel file.

## App Input Template

The app accepts one CSV format. Each row is one product line of an order. Column names are fixed and in `snake_case`.

| Column | Type | Required | Reason |
|---|---|---|---|
| `invoice` | str | Yes | Counts orders and identifies cancellations. |
| `stock_code` | str | Yes | Product key. Product names can change; codes do not. |
| `description` | str | No | Display only. If missing, the app shows `stock_code`. |
| `quantity` | int | Yes | Units sold. Needed for demand, forecast and stock. |
| `invoice_date` | datetime | Yes | Needed for trends and forecasts. |
| `price` | float | Yes | Unit price. Revenue = `quantity * price`. |
| `customer_id` | str | No | Not used in the MVP. Kept for later customer analysis. |

Rules:

- If a required column is missing, loading fails with an error that names the missing columns.
- Columns that are not in the template are dropped. Later, the app will show their names as a warning.
- Missing optional columns are added as empty columns, so later steps can always rely on all 7 columns.
- A value that cannot be converted to its column type (for example `not-a-date` or a quantity of `1.5`) makes loading fail with an error that names the column.
- Loading checks structure only (columns and types). Missing values and invalid rows are handled by the cleaning step.

IDs (`invoice`, `stock_code`, `customer_id`) are strings, not numbers: they are labels, never used in arithmetic, and may contain letters or leading zeros.

The demo dataset is converted to this template before loading. `Country` is not part of the template because no MVP feature uses it.

## Columns

Types are the types in the Parquet file. Counts are for the 1,044,848 rows in the Parquet file.

| Column | Type | Meaning | Example | Distinct | Missing |
|---|---|---|---|---|---|
| `Invoice` | str | Invoice number. 6 digits, optionally with a letter prefix: `C` = cancellation, `A` = accounting adjustment. | `489434`, `C489449` | 53,628 | 0 |
| `StockCode` | str | Product code. Usually 5 digits, optionally with a letter suffix for variants. A few codes are not products (see below). | `85048`, `79323P` | 5,305 | 0 |
| `Description` | str | Product name. Free text. | `WHITE HANGING HEART T-LIGHT HOLDER` | 5,698 | 4,275 (0.41%) |
| `Quantity` | int64 | Units on this line. Negative for cancellations and stock adjustments. | `12`, `-1` | 1,057 | 0 |
| `InvoiceDate` | datetime64 | Date and time of the invoice, to the minute. | `2009-12-01 07:45:00` | 47,635 | 0 |
| `Price` | float64 | Unit price in pounds sterling (GBP). | `6.95` | 2,807 | 0 |
| `Customer ID` | float64 | 5-digit customer number, 12346 to 18287. Stored as float only because of missing values; all present values are whole numbers. | `13085.0` | 5,942 | 235,287 (22.52%) |
| `Country` | str | Customer's country. 91.9% of rows are `United Kingdom`. | `United Kingdom`, `EIRE` | 43 | 0 |

**Derived value:** line revenue = `Quantity * Price`. The dataset has no revenue column.

### Consistency checks

- Every invoice has exactly one `Customer ID` and one `Country`.
- 83 invoices have more than one `InvoiceDate`. The difference is 1 to 9 minutes, so these are invoices entered across a minute boundary, not data errors.
- 1,232 of 4,950 stock codes have more than one `Description` (spelling changes, renamed products). Use `StockCode`, not `Description`, as the product key.
- 173 stock codes differ from another code only by letter case (for example `85123a` and `85123A`).
- `Country` includes `Unspecified` (756 rows).

### Non-product stock codes

These codes are services, fees or accounting entries. They must not count as product sales.

| StockCode | Meaning | Rows |
|---|---|---|
| `POST` | Postage | 2,086 |
| `DOT` | Dotcom postage | 1,425 |
| `M`, `m` | Manual entry | 1,403 |
| `C2` | Carriage | 277 |
| `D` | Discount | 173 |
| `S` | Samples | 102 |
| `BANK CHARGES` | Bank charges | 100 |
| `ADJUST`, `ADJUST2` | Adjustment | 70 |
| `AMAZONFEE` | Amazon fee | 36 |
| `TEST001`, `TEST002` | Test entries | 17 |
| `CRUK` | CRUK commission | 16 |
| `B` | Adjust bad debt | 6 |

Other codes that do not follow the 5-digit pattern (`DCGS...`, `gift_0001_...`, `PADS`, `SP1002`) look like real products or gift vouchers and need a closer look before cleaning.

## Data Quality Findings

Details and code are in `notebooks/01_first_look.ipynb`.

| # | Finding | Size | Status |
|---|---|---|---|
| 1 | The two Excel sheets overlap (2010-12-01 to 2010-12-09). | 22,523 rows | Fixed while loading |
| 2 | Mixed types and awkward names: `Invoice` and `StockCode` mix numbers and text; `Customer ID` is a float and its name contains a space. | 3 columns | Types fixed in Parquet; Decided (see Open Decisions 1-2) |
| 3 | Missing values in `Customer ID` and `Description`. | 235,287 rows (22.52%) and 4,275 rows (0.41%) | Open |
| 4 | Negative quantities have two meanings (see below). | 19,164 + 3,393 rows | Open |
| 5 | Rows that are not product sales: zero prices, negative prices, non-product stock codes. | 6,024 zero-price rows, 5 negative-price rows | Open |
| 6 | Fully identical rows inside a sheet. | 11,812 rows | Open |
| 7 | Calendar gaps: no invoices on Saturdays and UK holidays; December 2011 is a partial month (9 days). | 135 of 739 days | Open |

### Negative quantities

| Invoice starts with `C` | `Quantity` < 0 | Rows | Meaning |
|---|---|---|---|
| Yes | Yes | 19,164 | Cancellation |
| No | Yes | 3,393 | Stock adjustment. `Price` is always 0, `Customer ID` is always missing, descriptions like "damaged", "lost", "check". |
| Yes | No | 1 | Manual accounting entry (`StockCode` `M`, price 373.57) |

### Prices

- 6,024 rows have `Price` = 0: the 3,393 stock adjustments above and 2,631 rows with a positive quantity.
- 5 rows have a negative price. All are `StockCode` `B` ("Adjust bad debt") on invoices starting with `A`. A sixth `B` row has the same amount with a positive price.
- `Quantity` ranges from -80,995 to 80,995. The extremes are single orders that were cancelled right away (a line and its `C` invoice with the same quantity).

## Open Decisions

To be decided during cleaning (Days 3-4). Each decision should be written down here with the reason.

1. **Column names:** rename to `snake_case` (`customer_id`, `invoice_date`, ...)? **Decided:** yes. Names with spaces cannot be used as attributes (`df.Customer ID`) and mixed styles cause typos. See [App Input Template](#app-input-template).
2. **`Customer ID` type:** convert to a nullable integer (`Int64`) or a string? **Decided:** string. It is an identifier, not a quantity; other platforms use IDs with letters or leading zeros.
3. **Rows without `Customer ID`:** removing them hides 22.5% of rows from revenue. Keep them for sales and demand analysis, and filter them only for customer analysis? **Decided:** keep. Demand analysis does not need the customer, and removing them would hide 22.5% of sales.
4. **Cancellations:** remove them, or keep them so that net sales can be calculated? **Decided:** keep them as negative quantities. An order and its cancellation then add up to zero. Removing only the cancellation would keep orders that never happened (for example a line of 80,995 units that was cancelled the same day) and inflate demand. Cost: a cancellation on a later day creates a negative day, handled in the daily SKU table (Day 5).
5. **Stock adjustments:** these are not customer demand. Remove them from sales tables? **Decided:** remove (rule: negative quantity on an invoice that does not start with `C`).
6. **Non-product stock codes:** remove `POST`, `DOT`, `M`, `B` and similar codes from product-level tables? **Decided:** remove. Postage and fees are not product demand. The code list is a parameter of `clean_sales()` because every shop uses different codes; the list above is the default for the demo data. Gift vouchers (`GIFT_0001_...`) and `DCGS...` codes are still kept and need a later look.
7. **Zero-price rows with positive quantity:** free samples or data errors? Keep or remove? **Decided:** remove every row with `price <= 0`. The meaning is unclear and the rows are few. Negative prices are never valid sales.
8. **Identical rows:** real repeated lines or duplicates? Remove or keep? **Decided:** remove, and report how many. They cannot be verified and an export error is more likely. Impact is about 1% of rows.
9. **Stock code case:** convert `StockCode` to upper case so `85123a` and `85123A` are one product? **Decided:** yes (also strip spaces), before any other rule that uses `stock_code`.
10. **Missing `Description`:** fill from other rows with the same `StockCode`, or leave empty? **Decided:** leave empty. `description` is display only; the app shows `stock_code` instead.
11. **Calendar gaps:** in the daily SKU table, fill days without sales with 0. Treat Saturdays and holidays as closed days, not as zero demand? (Day 5)
12. **Rows with an empty required value** (`invoice`, `stock_code`, `quantity`, `invoice_date`, `price`): **Decided:** remove. A sale without a date, product, amount or price cannot be counted. The demo data has none, but user files may.

Rules run in this order in `clean_sales()`: 12, 9, 6, 5, 7, 8. Each removed row is counted once, by the first rule that removes it.
