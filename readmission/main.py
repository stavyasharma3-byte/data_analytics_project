"""30-day readmission prediction on synthetic (not real patient) data."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

OUT = Path(__file__).parent / "outputs"


def make_data(n=100_000, seed=42):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "age": rng.integers(18, 90, n),
        "gender": rng.choice(["Female", "Male"], n),
        "diagnosis": rng.choice(["Diabetes", "Heart", "Respiratory", "Injury", "Other"], n),
        "admission_type": rng.choice(["Emergency", "Urgent", "Elective"], n),
        "length_of_stay": 1 + rng.poisson(4, n),
        "procedures": rng.poisson(1.2, n),
        "previous_admissions": rng.poisson(0.8, n),
    })
    severity = df.diagnosis.map({"Heart": 3, "Diabetes": 2, "Respiratory": 2, "Other": 1, "Injury": 0})
    # Readmission is simulated from these assumed effects, plus randomness.
    score = (-4.6 + 0.75 * df.previous_admissions + 0.18 * df.length_of_stay
             + 0.35 * severity + 0.012 * df.age
             + 0.4 * (df.admission_type == "Emergency"))
    df["readmitted"] = rng.binomial(1, 1 / (1 + np.exp(-score)))
    df["severity_score"] = severity
    return df


def main():
    OUT.mkdir(exist_ok=True)
    df = make_data()
    y = df.pop("readmitted")
    X = pd.get_dummies(df, columns=["gender", "diagnosis", "admission_type"], dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42)
    X_fit, X_val, y_fit, y_val = train_test_split(
        X_train, y_train, test_size=0.2, stratify=y_train, random_state=42)

    weight = (y_fit == 0).sum() / y_fit.sum()
    models = {
        "Logistic Regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced")),
        "Random Forest": RandomForestClassifier(
            n_estimators=100, min_samples_leaf=50, class_weight="balanced",
            n_jobs=-1, random_state=42),
        "XGBoost": XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05,
                                 scale_pos_weight=weight, random_state=42),
    }
    val_auc = {}
    for name, m in models.items():
        m.fit(X_fit, y_fit)
        val_auc[name] = float(roc_auc_score(y_val, m.predict_proba(X_val)[:, 1]))
    best = max(val_auc, key=val_auc.get)
    model = models[best]
    prob = model.predict_proba(X_test)[:, 1]
    pred = (prob >= 0.5).astype(int)

    results = {
        "model": best,
        "readmission_rate": float(y.mean()),
        "validation_roc_auc": val_auc,
        "accuracy": accuracy_score(y_test, pred),
        "precision": precision_score(y_test, pred),
        "recall": recall_score(y_test, pred),
        "roc_auc": roc_auc_score(y_test, prob),
    }
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2))

    # SHAP explains the XGBoost model, whether or not it scored highest.
    sample = X_test.sample(2000, random_state=42)
    values = shap.TreeExplainer(models["XGBoost"]).shap_values(sample)
    shap.summary_plot(values, sample, show=False)
    plt.tight_layout()
    plt.savefig(OUT / "shap_summary.png", dpi=120)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
