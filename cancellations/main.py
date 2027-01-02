"""Find weekly spikes in order cancellations (UCI Online Retail II, Dec 2009 to Dec 2010)."""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard import build_dashboard

HERE = Path(__file__).parent
OUT = HERE / "outputs"

# A week is flagged only if it passes all four tests.
MIN_LINES = 100        # enough lines in the week
MIN_PRIOR_LINES = 500  # enough history to compare with
MIN_RISE = 0.05        # at least 5 percentage points above the baseline
MIN_Z = 3              # unlikely to be random variation


def add_flags(weekly):
    w = weekly.copy()
    w["rate"] = w.cancelled_lines / w.order_lines
    w["baseline"] = w.prior_cancelled / w.prior_lines
    # Two-proportion z-test: this week against all earlier weeks.
    pooled = (w.cancelled_lines + w.prior_cancelled) / (w.order_lines + w.prior_lines)
    se = np.sqrt(pooled * (1 - pooled) * (1 / w.order_lines + 1 / w.prior_lines))
    w["z"] = (w.rate - w.baseline) / se
    w["spike"] = ((w.order_lines >= MIN_LINES) & (w.prior_lines >= MIN_PRIOR_LINES)
                  & (w.rate - w.baseline >= MIN_RISE) & (w.z > MIN_Z))
    return w


def cancelled_in_week(con, country, week_start):
    """The cancelled product lines behind one flagged week."""
    return pd.read_sql("""
        SELECT DISTINCT invoice, stock_code, quantity, invoice_date, price, customer_id, country
        FROM transactions
        WHERE country = ? AND invoice LIKE 'C%' AND price > 0
          AND stock_code GLOB '[0-9][0-9][0-9][0-9][0-9]*'
          AND date(invoice_date, 'weekday 0', '-6 days') = ?
    """, con, params=(country, week_start))


def main():
    OUT.mkdir(exist_ok=True)
    raw = pd.read_csv(HERE / "data" / "online_retail_2009_2010.csv.gz",
                      dtype={"invoice": str, "stock_code": str, "customer_id": "Int64"})
    con = sqlite3.connect(":memory:")
    raw.to_sql("transactions", con, index=False)
    weekly = add_flags(pd.read_sql((HERE / "query.sql").read_text(), con))

    spikes, details = [], []
    for s in weekly[weekly.spike].sort_values("z", ascending=False).itertuples():
        lines = cancelled_in_week(con, s.country, s.week_start)
        by_customer = lines.customer_id.value_counts()
        spikes.append({
            "country": s.country,
            "week_start": s.week_start,
            "order_lines": int(s.order_lines),
            "cancelled_lines": int(s.cancelled_lines),
            "rate": round(float(s.rate), 4),
            "baseline": round(float(s.baseline), 4),
            "z": round(float(s.z), 1),
            "cancelled_value_gbp": round(float(-(lines.quantity * lines.price).sum()), 2),
            "cancelling_customers": int(lines.customer_id.nunique()),
            "top_customer_lines": int(by_customer.iloc[0]),
        })
        details.append(lines)
    con.close()

    weekly.to_csv(OUT / "weekly_by_country.csv", index=False)
    results = {"rows_in_file": len(raw),
               "product_lines_after_cleaning": int(weekly.order_lines.sum()),
               "overall_cancellation_rate": round(float(weekly.cancelled_lines.sum() / weekly.order_lines.sum()), 4),
               "spikes": spikes}
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2))
    build_dashboard(weekly, pd.concat(details), spikes, OUT / "cancellation_dashboard.xlsx",
                    (MIN_LINES, MIN_PRIOR_LINES, MIN_RISE, MIN_Z))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
