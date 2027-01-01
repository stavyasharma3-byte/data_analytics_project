"""Customer churn prediction on synthetic data."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

HERE = Path(__file__).parent
OUT = HERE / "outputs"


def make_data(n=10_000, seed=42):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "customer_id": np.arange(1, n + 1),
        "age": rng.integers(18, 75, n),
        "gender": rng.choice(["Female", "Male"], n),
        "location": rng.choice(["North", "South", "East", "West"], n),
        "contract_type": rng.choice(["Month-to-month", "One year", "Two year"], n, p=[.55, .25, .20]),
        "plan": rng.choice(["Basic", "Standard", "Premium"], n),
        "tenure": rng.integers(1, 73, n),
        "monthly_charges": rng.uniform(200, 2000, n).round(2),
        "login_frequency": rng.poisson(12, n),
        "session_minutes": rng.gamma(4, 6, n).round(1),
        "support_tickets": rng.poisson(1.5, n),
    })
    df["total_spend"] = (df.monthly_charges * df.tenure).round(2)
    # Churn is simulated from these assumed effects, plus randomness.
    score = (-1.4 + 1.6 * (df.contract_type == "Month-to-month") - 0.045 * df.tenure
             + 0.55 * df.support_tickets + 0.0011 * df.monthly_charges
             - 0.05 * df.login_frequency)
    df["churn"] = rng.binomial(1, 1 / (1 + np.exp(-score)))
    # Add gaps so the cleaning step has something to do.
    for col in ["session_minutes", "gender"]:
        df.loc[rng.choice(n, n // 50, replace=False), col] = np.nan
    return df


def main():
    OUT.mkdir(exist_ok=True)
    with sqlite3.connect(":memory:") as con:
        make_data().to_sql("customer_data", con, index=False)
        df = pd.read_sql((HERE / "query.sql").read_text(), con)

    df = df.drop_duplicates()
    df["avg_monthly_usage"] = df.login_frequency * df.session_minutes / df.tenure
    df["ticket_rate"] = df.support_tickets / df.tenure

    X = df.drop(columns=["customer_id", "churn"])
    y = df.churn
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42)

    cat = ["gender", "location", "contract_type", "plan"]
    num = [c for c in X.columns if c not in cat]
    # Imputation and scaling are fitted on training folds only.
    prep = ColumnTransformer([
        ("num", Pipeline([("fill", SimpleImputer(strategy="mean")),
                          ("scale", StandardScaler())]), num),
        ("cat", Pipeline([("fill", SimpleImputer(strategy="most_frequent")),
                          ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cat),
    ])
    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=10,
                                                class_weight="balanced", random_state=42),
        "XGBoost": XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05,
                                 scale_pos_weight=(y_train == 0).sum() / y_train.sum(),
                                 random_state=42),
    }
    pipes = {k: Pipeline([("prep", prep), ("model", m)]) for k, m in models.items()}
    cv = {k: cross_val_score(p, X_train, y_train, cv=5, scoring="roc_auc").mean()
          for k, p in pipes.items()}
    best = max(cv, key=cv.get)
    model = pipes[best].fit(X_train, y_train)
    pred = model.predict(X_test)
    prob = model.predict_proba(X_test)[:, 1]

    results = {
        "model": best,
        "churn_rate": float(y.mean()),
        "cv_roc_auc": {k: float(v) for k, v in cv.items()},
        "accuracy": accuracy_score(y_test, pred),
        "precision": precision_score(y_test, pred),
        "recall": recall_score(y_test, pred),
        "f1": f1_score(y_test, pred),
        "roc_auc": roc_auc_score(y_test, prob),
    }
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2))

    df.groupby("contract_type").churn.mean().plot.bar(rot=0, title="Churn rate by contract")
    plt.tight_layout()
    plt.savefig(OUT / "churn_by_contract.png", dpi=120)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
