"""Customer churn prediction on the UCI Iranian Churn dataset."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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


def main():
    OUT.mkdir(exist_ok=True)
    raw = pd.read_csv(HERE / "data" / "Customer_Churn.csv")
    # Some source column names contain double spaces.
    raw.columns = ["_".join(c.lower().split()) for c in raw.columns]
    with sqlite3.connect(":memory:") as con:
        raw.to_sql("customer_data", con, index=False)
        df = pd.read_sql((HERE / "query.sql").read_text(), con)

    # Identical rows could land in both train and test, so keep one of each.
    df = df.drop_duplicates()
    calls = df.frequency_of_use.clip(lower=1)
    df["seconds_per_call"] = df.seconds_of_use / calls
    df["failure_rate"] = df.call_failure / calls

    X = df.drop(columns=["churn"])
    y = df.churn
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42)

    cat = ["tariff_plan", "status"]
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
        "rows_after_removing_duplicates": len(df),
        "test_rows": len(y_test),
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

    df.groupby("complains").churn.mean().rename(index={0: "No complaint", 1: "Complained"}).plot.bar(
        rot=0, xlabel="", title="Churn rate by complaint")
    plt.tight_layout()
    plt.savefig(OUT / "churn_by_complaint.png", dpi=120)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
