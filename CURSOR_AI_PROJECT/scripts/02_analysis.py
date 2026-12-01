"""
Sales Data Modelling & KPI Dashboard - step 2: answer the business questions from the star schema.

Run:  python scripts/02_analysis.py      (needs 01_clean_and_model.py run first)
Writes the answer tables to outputs/analysis/*.csv and prints them.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN, OUT = ROOT / "data" / "clean", ROOT / "outputs" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)

fact = pd.read_csv(CLEAN / "fact_orders.csv")
prod = pd.read_csv(CLEAN / "dim_product.csv")
reg = pd.read_csv(CLEAN / "dim_region.csv")
date = pd.read_csv(CLEAN / "dim_date.csv")

df = (fact.merge(prod[["product_id", "product_name", "category", "sub_category"]], on="product_id")
          .merge(reg, on="region_id")
          .merge(date[["date_key", "year", "month", "year_month", "quarter"]], on="date_key"))
# Revenue and profit are NET of returns (return rows carry negative sales and profit).


def margin(t):
    t["margin_pct"] = (t.profit / t.revenue * 100).round(2)
    return t


def agg(by):
    return margin(df.groupby(by).agg(revenue=("sales_amount", "sum"), profit=("profit", "sum"),
                                     orders=("order_id", "nunique"), units=("quantity", "sum"))
                    .round(2).reset_index())


answers = {}

# Q1 Top 10 products by revenue (known products only)
p = agg(["product_id", "product_name", "category"])
answers["q1_top10_products_by_revenue"] = (p[p.product_id != "P_UNKNOWN"]
                                           .nlargest(10, "revenue").reset_index(drop=True))

# Q2 Regions by profit (and states within)
answers["q2_profit_by_region"] = agg("region").sort_values("profit", ascending=False)
answers["q2b_profit_by_state"] = agg(["region", "state"]).sort_values("profit", ascending=False)

# Q3 Monthly revenue and profit
answers["q3_monthly_revenue_profit"] = agg("year_month").sort_values("year_month")
answers["q3b_yearly"] = agg("year")

# Q4 High revenue but low margin: revenue in the top half AND margin in the bottom quartile
known = p[p.product_id != "P_UNKNOWN"].copy()
rev_cut, mar_cut = known.revenue.median(), known.margin_pct.quantile(0.25)
q4 = known[(known.revenue >= rev_cut) & (known.margin_pct <= mar_cut)]
answers["q4_high_revenue_low_margin"] = q4.sort_values("revenue", ascending=False)

# Extra context used in the write-up
answers["x_category_performance"] = agg("category").sort_values("revenue", ascending=False)
answers["x_margin_by_discount"] = agg("discount")
answers["x_returns"] = df[df.is_return].groupby("category").agg(
    returns=("order_id", "count"), revenue_reversed=("sales_amount", "sum")).reset_index()

for name, t in answers.items():
    t.to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n=== {name} ===\n{t.to_string(index=False)}")
print(f"\nQ4 thresholds: revenue >= {rev_cut:,.0f} (median), margin <= {mar_cut:.1f}% (25th pct)")
