"""
Sales Data Modelling & KPI Dashboard - step 1: clean the raw data and build the star schema.

Run from the project folder:   python scripts/01_clean_and_model.py
Reads  data/raw/*.csv   ->   writes data/clean/*.csv  and  data/clean/data_quality_log.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

log = []  # every cleaning decision, with the number of rows it touched


def note(table, issue, rows, action):
    log.append({"table": table, "issue": issue, "rows_affected": int(rows), "action": action})


# ---------------------------------------------------------------- customers
cust = pd.read_csv(RAW / "customers_raw.csv")
n_dup = cust.duplicated().sum()
n_dup_id = cust.customer_id.duplicated().sum()
note("customers", "exact duplicate rows", n_dup, "dropped, kept first occurrence")
cust = cust.drop_duplicates()
assert cust.customer_id.is_unique, "same customer_id with different attributes - needs review"
note("customers", "duplicate customer_id after removing exact dups", n_dup_id - n_dup, "none left")

cust["signup_date"] = pd.to_datetime(cust.signup_date)
cust["age_group"] = pd.cut(cust.age, [17, 24, 34, 44, 54, 65],
                           labels=["18-24", "25-34", "35-44", "45-54", "55-65"]).astype(str)
# unknown member: orders with a blank customer_id point here instead of being thrown away
unknown_c = pd.DataFrame([{"customer_id": "C_UNKNOWN", "customer_name": "Unknown customer",
                           "gender": "Unknown", "age": pd.NA, "customer_segment": "Unknown",
                           "signup_date": pd.NaT, "age_group": "Unknown"}])
dim_customer = pd.concat([cust, unknown_c], ignore_index=True)

# ---------------------------------------------------------------- products
prod = pd.read_csv(RAW / "products_raw.csv")
prod["category_raw"] = prod.category
prod["category"] = prod.category.str.strip().str.title().str.replace("And", "&")
n_fmt = (prod.category != prod.category_raw).sum()
note("products", "category casing/whitespace ('electronics', 'OFFICE SUPPLIES', 'Furniture ')",
     n_fmt, "trimmed and title-cased")

# Each sub-category should belong to exactly one category. The product name also
# starts with the sub-category ("Chairs Product 12"), so sub-category is the trusted field.
SUBCAT_TO_CAT = {
    "Accessories": "Electronics", "Laptops": "Electronics", "Mobiles": "Electronics",
    "Men": "Clothing", "Women": "Clothing", "Kids": "Clothing",
    "Chairs": "Furniture", "Tables": "Furniture", "Storage": "Furniture",
    "Appliances": "Home & Kitchen", "Cookware": "Home & Kitchen", "Decor": "Home & Kitchen",
    "Paper": "Office Supplies", "Printers": "Office Supplies", "Stationery": "Office Supplies",
}
assert set(prod.sub_category) <= set(SUBCAT_TO_CAT), "new sub-category found"
expected = prod.sub_category.map(SUBCAT_TO_CAT)
prod["category_mismatch_flag"] = prod.category != expected
note("products", "category does not match sub-category (e.g. 'Women' under Electronics)",
     prod.category_mismatch_flag.sum(), "flagged, category corrected from sub-category")
prod["category"] = expected
prod["unit_margin_pct"] = ((prod.selling_price - prod.cost) / prod.selling_price * 100).round(2)
unknown_p = pd.DataFrame([{"product_id": "P_UNKNOWN", "product_name": "Unknown product",
                           "category": "Unknown", "sub_category": "Unknown",
                           "category_raw": "", "category_mismatch_flag": False}])
dim_product = pd.concat([prod, unknown_p], ignore_index=True)[
    ["product_id", "product_name", "category", "sub_category", "cost", "selling_price",
     "unit_margin_pct", "category_raw", "category_mismatch_flag"]]

# ---------------------------------------------------------------- regions
reg = pd.read_csv(RAW / "regions_raw.csv")
assert reg.region_id.is_unique and reg.notna().all().all()
note("regions", "no issues found (20 unique states, 5 regions)", 0, "copied as dim_region")
dim_region = reg

# ---------------------------------------------------------------- orders (fact)
o = pd.read_csv(RAW / "orders_raw.csv")
n0 = len(o)
n_dup = o.duplicated().sum()
o = o.drop_duplicates()
note("orders", "exact duplicate transactions", n_dup, "dropped")
assert o.order_id.is_unique

o["order_date"] = pd.to_datetime(o.order_date, errors="coerce")
bad_date = o.order_date.isna()
rejected = o[bad_date].assign(reject_reason="invalid order_date ('not_a_date')")
note("orders", "invalid order_date ('not_a_date')", bad_date.sum(),
     "moved to orders_rejected.csv - a sale without a date cannot be placed in time")
o = o[~bad_date].copy()

o["is_missing_customer"] = o.customer_id.isna()
o["is_missing_product"] = o.product_id.isna()
note("orders", "blank customer_id", o.is_missing_customer.sum(),
     "kept, mapped to C_UNKNOWN (the revenue is real)")
note("orders", "blank product_id", o.is_missing_product.sum(),
     "kept, mapped to P_UNKNOWN (shows as category 'Unknown')")
o["customer_id"] = o.customer_id.fillna("C_UNKNOWN")
o["product_id"] = o.product_id.fillna("P_UNKNOWN")

o["is_return"] = o.quantity < 0
note("orders", "negative quantity (returns)", o.is_return.sum(), "kept, is_return = True")
# In return rows cost_amount was stored as positive while sales and profit are negative,
# so sales - cost != profit. Negate cost so the row is a clean reversal.
fix = o.is_return & (o.cost_amount > 0)
o.loc[fix, "cost_amount"] = -o.loc[fix, "cost_amount"]
note("orders", "return rows with positive cost_amount (sales - cost != profit)", fix.sum(),
     "cost_amount negated so sales - cost = profit")
assert ((o.sales_amount - o.cost_amount - o.profit).abs() < 0.02).all()

o["date_key"] = o.order_date.dt.strftime("%Y%m%d").astype(int)
fact_orders = o[["order_id", "date_key", "order_date", "customer_id", "product_id", "region_id",
                 "quantity", "discount", "sales_amount", "cost_amount", "profit",
                 "is_return", "is_missing_customer", "is_missing_product"]]
note("orders", "rows in -> rows in fact", n0, f"{n0} raw -> {len(fact_orders)} fact rows")

# ---------------------------------------------------------------- dim_date
dates = pd.Series(sorted(fact_orders.order_date.unique()))
dim_date = pd.DataFrame({
    "date_key": dates.dt.strftime("%Y%m%d").astype(int),
    "date": dates.dt.date,
    "day": dates.dt.day,
    "month": dates.dt.month,
    "month_name": dates.dt.month_name(),
    "quarter": dates.dt.quarter,
    "year": dates.dt.year,
    "year_month": dates.dt.strftime("%Y-%m"),
    "day_of_week": dates.dt.day_name(),
    "is_weekend": dates.dt.dayofweek >= 5,
})

# ---------------------------------------------------------------- integrity checks
for col, dim, key in [("customer_id", dim_customer, "customer_id"),
                      ("product_id", dim_product, "product_id"),
                      ("region_id", dim_region, "region_id"),
                      ("date_key", dim_date, "date_key")]:
    assert dim[key].is_unique, f"{key} not unique"
    assert fact_orders[col].isin(dim[key]).all(), f"orphan {col} in fact"

# ---------------------------------------------------------------- save
fact_orders.to_csv(CLEAN / "fact_orders.csv", index=False)
dim_customer.to_csv(CLEAN / "dim_customer.csv", index=False)
dim_product.to_csv(CLEAN / "dim_product.csv", index=False)
dim_region.to_csv(CLEAN / "dim_region.csv", index=False)
dim_date.to_csv(CLEAN / "dim_date.csv", index=False)
rejected.to_csv(CLEAN / "orders_rejected.csv", index=False)
pd.DataFrame(log).to_csv(CLEAN / "data_quality_log.csv", index=False)

print(pd.DataFrame(log).to_string(index=False))
for name, df in [("fact_orders", fact_orders), ("dim_customer", dim_customer),
                 ("dim_product", dim_product), ("dim_region", dim_region), ("dim_date", dim_date)]:
    print(f"{name:13s} {df.shape}")
