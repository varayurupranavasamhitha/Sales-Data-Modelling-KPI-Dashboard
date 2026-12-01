# Sales Data Modelling & KPI Dashboard

Cleaned four raw e-commerce files (about 27K records), built a star-schema data model, analysed sales and margin, and put the results in an Excel dashboard with Year, Region and Category filters.

**Tools:** Python (pandas) for cleaning and checks, Excel (SUMIFS, COUNTIFS, INDEX/MATCH, charts) for the dashboard. AI coding assistants were used to speed up writing the code; every step was checked against the source data (see "How I checked the numbers").

![Dashboard preview](docs/dashboard_preview.png)

## Business problem

An Indian e-commerce company has two years of orders (Jan 2024 to Dec 2025) spread across four raw CSV files. The data has duplicates, invalid dates, missing IDs and mis-categorised products, so management cannot reliably see where revenue and profit come from. Goal: clean the data, model it for reporting, answer four business questions and give management a dashboard they can filter.

1. Top 10 products by revenue
2. Which regions earn the most profit
3. Monthly revenue and profit
4. Products with high revenue but low margin

## Data

| File | Rows | What it holds |
| --- | --- | --- |
| orders_raw.csv | 25,050 | one row per order line (sales, cost, profit, discount) |
| customers_raw.csv | 2,010 | customer, segment, age, signup date |
| products_raw.csv | 100 | product, category, sub-category, cost, price |
| regions_raw.csv | 20 | state and region |

27,180 raw records in total. The data is a practice dataset, so it is synthetic.

## Cleaning

| Problem | Rows | What I did |
| --- | --- | --- |
| Duplicate customers | 10 | removed exact duplicates |
| Duplicate orders | 50 | removed exact duplicates |
| Invalid order date ("not_a_date") | 10 | moved to `orders_rejected.csv` (cannot be placed in time) |
| Missing customer ID | 60 | kept, mapped to an "Unknown" customer (real revenue) |
| Missing product ID | 35 | kept, mapped to an "Unknown" product |
| Inconsistent category text and wrong category | 12 | trimmed/standardised, category taken from sub-category, original kept in `category_raw` |
| Returns (negative quantity) | 15 | flagged `is_return`; cost made negative so sales - cost = profit holds |

25,050 raw order rows became 24,990 clean rows. Every change and its row count is in `data/clean/data_quality_log.csv` and on the `Cleaning_Log` sheet.

## Data model (star schema)

```
                 dim_date
                    |
dim_customer --- fact_orders --- dim_product
                    |
                dim_region
```

- **fact_orders**: one row per order line; measures are quantity, discount, sales, cost and profit
- **dim_customer, dim_product, dim_region, dim_date**: descriptive tables joined on their keys (one-to-many)
- Unknown members (`C_UNKNOWN`, `P_UNKNOWN`) keep orders with missing IDs in the totals
- The cleaning script asserts that every foreign key finds its dimension row

## Excel dashboard

`excel/Sales_KPI_Dashboard.xlsx`

| Sheet | Purpose |
| --- | --- |
| Dashboard | KPI cards, monthly revenue/profit, monthly margin, revenue by category, profit by region, top 10 products |
| Insights | findings and suggested actions |
| Cleaning_Log | what was wrong and how it was fixed |
| Calc | the formulas that feed the dashboard |
| fact_orders, dim_* | the star-schema tables |

Pick **Year, Region and Category** from the three drop-downs at the top (yellow cells) and every KPI, chart and the top 10 table updates. Each filter change recalculates the workbook, so give it a moment.

The KPIs use plain Excel formulas (SUMIFS, COUNTIFS, INDEX/MATCH) over named ranges. A Power Pivot / DAX version of the same measures, with real slicers, is described step by step in [`excel/DAX_and_Power_Pivot_guide.md`](excel/DAX_and_Power_Pivot_guide.md).

## Key findings

- Revenue **INR 29.5M**, profit **INR 6.76M**, margin **22.9%** (2024 to 2025, net of returns)
- Monthly margin stays **stable between 21.8% and 24.1%**
- Revenue is flat: 2025 is only 0.4% above 2024
- **Cookware and Mobiles** have large revenue but below-average margin (Cookware 21.6%, Mobiles 19.7% vs 22.9% overall). Cookware Product 89 (9.6%), Cookware Product 64 (10.7%) and Mobiles Product 66 (12.1%) are on the 10-product high-revenue, low-margin list, a candidate for pricing review
- Margin falls from 26.9% with no discount to 9.4% at a 20% discount; all 570 loss-making orders carried a 15% or 20% discount
- North earns the most profit only because it has more states; margin is about 23% in every region

## How I checked the numbers

- Row counts reconcile: 25,050 raw - 50 duplicates - 10 bad dates = 24,990 fact rows
- The cleaning script has assertions (unique keys, sales - cost = profit on every row, no orphan keys)
- Workbook totals match the pandas totals exactly (revenue 29,485,373.83; profit 6,756,616.46; 24,975 orders; 2,000 customers)
- A filtered case (2025, South, Furniture) was recalculated and matched pandas to the paisa

## Repo structure

```
data/raw/            original CSVs
data/clean/          star-schema tables, rejected rows, data quality log
scripts/             01_clean_and_model.py, 02_analysis.py
outputs/analysis/    answer tables for the four questions
excel/               Sales_KPI_Dashboard.xlsx and the Power Pivot / DAX guide
docs/                dashboard preview
```

## Run it yourself

```bash
pip install -r requirements.txt
python scripts/01_clean_and_model.py   # data/raw -> data/clean
python scripts/02_analysis.py          # data/clean -> outputs/analysis
```

Then open `excel/Sales_KPI_Dashboard.xlsx` in Excel.
