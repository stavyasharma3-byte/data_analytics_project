"""Catch return-rate spikes by brand and business type (synthetic data)."""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard import build_dashboard

HERE = Path(__file__).parent
OUT = HERE / "outputs"

RECENT_DAYS = 7     # window being checked
MIN_ORDERS = 100    # ignore tiny groups
MIN_RISE = 0.05     # rise of at least 5 percentage points
Z = 3               # and well beyond normal random variation

REASONS = ["Size/fit", "Quality", "Image mismatch", "Wrong product", "Other"]


def make_data(seed=42, days=60, per_day=600):
    rng = np.random.default_rng(seed)
    n = days * per_day
    dates = pd.date_range(end="2026-12-31", periods=days).repeat(per_day)
    df = pd.DataFrame({
        "order_id": np.arange(1, n + 1),
        "order_date": dates,
        "brand": rng.choice(["Brand A", "Brand B", "Brand C", "Brand D", "Brand E", "Brand F"], n),
        "business_type": rng.choice(["Apparel", "Footwear"], n),
        "style": rng.choice(["S1", "S2", "S3", "S4"], n),
        "city": rng.choice(["Delhi", "Mumbai", "Bengaluru", "Pune", "Jaipur"], n),
        "customer_type": rng.choice(["New", "Repeat"], n, p=[.3, .7]),
        "payment_mode": rng.choice(["COD", "Prepaid"], n, p=[.4, .6]),
        "warehouse": rng.choice(["WH North", "WH West", "WH South"], n),
    })
    df["returned"] = rng.binomial(1, 0.20, n)
    df["reason"] = np.where(df.returned == 1,
                            rng.choice(REASONS, n, p=[.40, .20, .15, .10, .15]), "")

    # Planted problem: one style starts coming back for size/fit in the last week.
    hit = ((df.brand == "Brand C") & (df.business_type == "Footwear") & (df["style"] == "S2")
           & (df.order_date >= df.order_date.max() - pd.Timedelta(days=RECENT_DAYS - 1))
           & (df.returned == 0) & (rng.random(n) < 0.55))
    df.loc[hit, "returned"] = 1
    df.loc[hit, "reason"] = "Size/fit"
    return df


def find_spikes(df):
    recent_start = df.order_date.max() - pd.Timedelta(days=RECENT_DAYS - 1)
    with sqlite3.connect(":memory:") as con:
        df.assign(order_date=df.order_date.dt.strftime("%Y-%m-%d")).to_sql("orders", con, index=False)
        t = pd.read_sql((HERE / "query.sql").read_text(), con,
                        params={"recent_start": recent_start.strftime("%Y-%m-%d")})
    t = t.pivot(index=["brand", "business_type"], columns="period", values=["orders", "returns"])
    t.columns = [f"{period}_{measure}" for measure, period in t.columns]
    t["baseline_rate"] = t.baseline_returns / t.baseline_orders
    t["recent_rate"] = t.recent_returns / t.recent_orders
    noise = np.sqrt(t.baseline_rate * (1 - t.baseline_rate) / t.recent_orders)
    t["z_score"] = (t.recent_rate - t.baseline_rate) / noise
    t["spike"] = ((t.recent_orders >= MIN_ORDERS)
                  & (t.recent_rate - t.baseline_rate >= MIN_RISE)
                  & (t.z_score > Z))
    return t.reset_index().sort_values("z_score", ascending=False)


def main():
    OUT.mkdir(exist_ok=True)
    df = make_data()
    summary = find_spikes(df)
    summary.round(3).to_csv(OUT / "brand_summary.csv", index=False)
    print(summary.round(3).to_string(index=False))
    build_dashboard(df, summary, OUT / "returns_dashboard.xlsx",
                    RECENT_DAYS, MIN_ORDERS, MIN_RISE, Z, REASONS)


if __name__ == "__main__":
    main()
