"""30-day readmission prediction for diabetic inpatients (UCI Diabetes 130-US Hospitals)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

HERE = Path(__file__).parent
OUT = HERE / "outputs"


def diagnosis_group(code):
    """Group an ICD-9 code into a broad category."""
    if pd.isna(code):
        return "Missing"
    if code.startswith("250"):
        return "Diabetes"
    if code[0] in "VE":
        return "Other"
    n = int(float(code))
    if 390 <= n <= 459 or n == 785:
        return "Circulatory"
    if 460 <= n <= 519 or n == 786:
        return "Respiratory"
    if 520 <= n <= 579 or n == 787:
        return "Digestive"
    if 800 <= n <= 999:
        return "Injury"
    return "Other"


def load_data():
    # "?" marks a missing value. "None" in the lab columns means "not tested".
    df = pd.read_csv(HERE / "data" / "diabetic_data.csv.gz", na_values="?",
                     keep_default_na=False, low_memory=False)
    # Patients who died or went to hospice cannot be meaningfully readmitted.
    df = df[~df.discharge_disposition_id.isin([11, 13, 14, 19, 20, 21])].copy()
    df["readmitted_30d"] = (df.readmitted == "<30").astype(int)
    df["age"] = df.age.str.extract(r"\[(\d+)", expand=False).astype(int) + 5
    df["diagnosis"] = df.diag_1.map(diagnosis_group)
    return df


def split(X, y, groups):
    """80/20 split that keeps all of one patient's visits on the same side."""
    train, test = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
                       .split(X, y, groups))
    return X.iloc[train], X.iloc[test], y.iloc[train], y.iloc[test], groups.iloc[train]


def main():
    OUT.mkdir(exist_ok=True)
    df = load_data()
    y = df.readmitted_30d
    numeric = ["age", "time_in_hospital", "num_lab_procedures", "num_procedures",
               "num_medications", "number_outpatient", "number_emergency",
               "number_inpatient", "number_diagnoses"]
    categorical = ["race", "gender", "admission_type_id", "discharge_disposition_id",
                   "admission_source_id", "diagnosis", "A1Cresult", "max_glu_serum",
                   "insulin", "change", "diabetesMed"]
    X = pd.get_dummies(df[numeric + categorical].fillna({"race": "Unknown"}),
                       columns=categorical, dtype=int)

    X_train, X_test, y_train, y_test, g_train = split(X, y, df.patient_nbr)
    X_fit, X_val, y_fit, y_val, _ = split(X_train, y_train, g_train)

    weight = (y_fit == 0).sum() / y_fit.sum()
    models = {
        "Logistic Regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")),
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
        "encounters_used": len(df),
        "test_rows": len(y_test),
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
