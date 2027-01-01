"""E-commerce KPIs, cohorts and funnel on synthetic data."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
OUT = HERE / "outputs"


def make_data(con, seed=42):
    rng = np.random.default_rng(seed)
    n_customers, n_orders, n_products = 3000, 12000, 100
    customers = pd.DataFrame({
        "customer_id": np.arange(n_customers),
        "source": rng.choice(["Search", "Social", "Email", "Direct"], n_customers),
    })
    categories = rng.choice(["Electronics", "Fashion", "Home", "Beauty"], n_products)
    prices = np.where(categories == "Electronics",
                      rng.uniform(1000, 5000, n_products),
                      rng.uniform(200, 2000, n_products)).round(2)
    products = pd.DataFrame({"product_id": np.arange(n_products),
                             "product_category": categories, "price": prices})
    product_id = rng.integers(0, n_products, n_orders)
    orders = pd.DataFrame({
        "order_id": np.arange(n_orders),
        "customer_id": rng.integers(0, n_customers, n_orders),
        "product_id": product_id,
        "order_date": (pd.Timestamp("2025-01-01")
                       + pd.to_timedelta(rng.integers(0, 365, n_orders), unit="D")).strftime("%Y-%m-%d"),
        "revenue": prices[product_id],
        "status": rng.choice(["completed", "cancelled", "refunded"], n_orders, p=[.92, .05, .03]),
    })
    for name, table in [("customers", customers), ("products", products), ("orders", orders)]:
        table.to_sql(name, con, index=False)


def funnel(seed=42, sessions=60_000):
    """Simulate sessions; each stage is a subset of the one before."""
    rng = np.random.default_rng(seed)
    stages = {"Product view": sessions}
    for name, rate in [("Add to cart", .42), ("Checkout", .50), ("Purchase", .65)]:
        stages[name] = int(rng.binomial(list(stages.values())[-1], rate))
    return stages


def main():
    OUT.mkdir(exist_ok=True)
    with sqlite3.connect(":memory:") as con:
        make_data(con)
        df = pd.read_sql((HERE / "query.sql").read_text(), con, parse_dates=["order_date"])
    df = df.drop_duplicates("order_id")
    df["month"] = df.order_date.dt.to_period("M")

    first = df.groupby("customer_id").month.transform("min")
    df["cohort"] = first
    df["months_since_first"] = (df.month - first).apply(lambda d: d.n)
    cohorts = df.pivot_table(index="cohort", columns="months_since_first",
                             values="customer_id", aggfunc="nunique")
    cohorts.div(cohorts[0], axis=0).round(3).to_csv(OUT / "cohort_retention.csv")

    stages = funnel()
    by_category = df.groupby("product_category").revenue.sum()
    results = {
        "gmv": float(df.revenue.sum()),
        "orders": int(len(df)),
        "average_order_value": float(df.revenue.mean()),
        "funnel": stages,
        "cart_abandonment": 1 - stages["Purchase"] / stages["Add to cart"],
        "revenue_share_by_category": (by_category / by_category.sum()).round(3).to_dict(),
    }
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2))

    df.groupby("month").revenue.sum().plot(title="Monthly revenue")
    plt.tight_layout()
    plt.savefig(OUT / "monthly_revenue.png", dpi=120)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
