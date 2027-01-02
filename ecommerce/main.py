"""E-commerce KPIs, cohorts and order funnel on real Olist data (Brazil, 2016-2018)."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
OUT = HERE / "outputs"


def main():
    OUT.mkdir(exist_ok=True)
    con = sqlite3.connect(":memory:")
    for name in ["orders", "order_items", "products", "customers", "categories"]:
        pd.read_csv(HERE / "data" / f"{name}.csv.gz").to_sql(name, con, index=False)
    df = pd.read_sql((HERE / "query.sql").read_text(), con, parse_dates=["order_date"])

    # Order lifecycle: each stage requires all the stages before it.
    orders = pd.read_sql("SELECT * FROM orders", con)
    con.close()
    reached = pd.Series(True, index=orders.index)
    funnel = {"Placed": len(orders)}
    for stage, col in [("Approved", "order_approved_at"),
                       ("Shipped", "order_delivered_carrier_date"),
                       ("Delivered", "order_delivered_customer_date")]:
        reached &= orders[col].notna()
        funnel[stage] = int(reached.sum())

    per_order = df.groupby("order_id").agg(value=("price", "sum"), late=("late", "max"),
                                           customer=("customer_id", "first"))
    per_customer = per_order.groupby("customer").size()

    # Monthly cohorts by first delivered order.
    df["month"] = df.order_date.dt.to_period("M")
    df["cohort"] = df.groupby("customer_id").month.transform("min")
    df["months_since_first"] = (df.month - df.cohort).apply(lambda d: d.n)
    cohorts = df.pivot_table(index="cohort", columns="months_since_first",
                             values="customer_id", aggfunc="nunique")
    retention = cohorts.div(cohorts[0], axis=0)
    # Months that have not happened yet stay blank; months with no buyers are 0.
    last = df.month.max()
    for cohort in retention.index:
        seen = [c for c in retention.columns if c <= (last - cohort).n]
        retention.loc[cohort, seen] = retention.loc[cohort, seen].fillna(0)
    retention.round(4).to_csv(OUT / "cohort_retention.csv")

    # Average month-1 retention, weighted by cohort size (cohorts with a month 1 only).
    eligible = cohorts[cohorts.index < last]
    month1 = eligible.get(1).fillna(0).sum() / eligible[0].sum()

    share = (df.groupby("category").price.sum() / df.price.sum()).sort_values(ascending=False)
    results = {
        "orders_in_file": len(orders),
        "delivered_orders": len(per_order),
        "gmv_brl": round(float(df.price.sum()), 2),
        "average_order_value_brl": round(float(per_order.value.mean()), 2),
        "customers": len(per_customer),
        "repeat_customer_rate": round(float((per_customer > 1).mean()), 4),
        "month_1_retention": round(float(month1), 4),
        "late_delivery_rate": round(float(per_order.late.mean()), 4),
        "funnel": funnel,
        "top_5_category_share": share.head(5).round(3).to_dict(),
    }
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2))

    monthly = df[df.order_date >= "2017-01-01"].groupby("month").price.sum()
    monthly.plot(title="Monthly GMV, delivered orders (BRL)")
    plt.tight_layout()
    plt.savefig(OUT / "monthly_revenue.png", dpi=120)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
