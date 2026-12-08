from pathlib import Path

import joblib
import matplotlib
import matplotlib.pyplot as plt
import mlflow
import pandas as pd
import shap
from lightgbm import LGBMClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from fraud_mlops.training.metrics import (
    compute_financial_metrics,
    predict_by_expected_cost,
    recall_at_max_fpr,
)

matplotlib.use("Agg")

FEATURE_COLS = [
    "amount",
    "tx_count_5m",
    "amount_sum_1h",
    "dist_from_last_tx_km",
    "speed_kmh",
    "avg_ticket_30d",
    "amount_to_avg_ticket_ratio",
    "foreign_tx_ratio_30d",
    "is_different_country",
    "is_ecommerce",
    "hour_sin",
    "hour_cos",
]


def train_and_evaluate(
    data_path: Path = Path("data/processed/features_offline.parquet"),
):
    df = pd.read_parquet(data_path)
    n = len(df)
    train_end = int(n * 0.7)
    val_end = int(n * 0.85)

    train_df = df.iloc[:train_end]
    val_df = df.iloc[train_end:val_end]
    test_df = df.iloc[val_end:]

    X_train, y_train = train_df[FEATURE_COLS], train_df["is_fraud"].to_numpy()
    X_val, y_val = val_df[FEATURE_COLS], val_df["is_fraud"].to_numpy()
    X_test, y_test = test_df[FEATURE_COLS], test_df["is_fraud"].to_numpy()
    test_amounts = test_df["amount"].to_numpy()

    params = {
        "n_estimators": 400,
        "learning_rate": 0.05,
        "num_leaves": 31,
        "random_state": 42,
        "verbose": -1,
    }
    model = LGBMClassifier(**params)
    model.fit(X_train, y_train)

    raw_val_probs = model.predict_proba(X_val)[:, 1]
    calibrator = IsotonicRegression(out_of_bounds="clip")
    calibrator.fit(raw_val_probs, y_val)

    raw_test_probs = model.predict_proba(X_test)[:, 1]
    cal_test_probs = calibrator.predict(raw_test_probs)

    pr_auc = float(average_precision_score(y_test, cal_test_probs))
    roc_auc = float(roc_auc_score(y_test, cal_test_probs))
    recall_1_5 = recall_at_max_fpr(y_test, cal_test_probs, max_fpr=0.015)
    brier_raw = float(brier_score_loss(y_test, raw_test_probs))
    brier_cal = float(brier_score_loss(y_test, cal_test_probs))

    preds_fixed = (cal_test_probs >= 0.5).astype(int)
    preds_cost = predict_by_expected_cost(cal_test_probs, test_amounts)

    fin_fixed = compute_financial_metrics(y_test, preds_fixed, test_amounts)
    fin_cost = compute_financial_metrics(y_test, preds_cost, test_amounts)

    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    shap_path = reports_dir / "shap_summary.png"

    X_sample = X_test.iloc[:2000]
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_sample)

    if isinstance(shap_values, list):
        shap_values = shap_values[1]

    plt.figure()
    shap.summary_plot(shap_values, X_sample, show=False)
    plt.savefig(shap_path, bbox_inches="tight", dpi=150)
    plt.close()

    calibrator_path = reports_dir / "calibrator.joblib"
    joblib.dump(calibrator, calibrator_path)

    mlflow.set_experiment("realtime-fraud-detection")
    with mlflow.start_run(run_name="lgbm_v1_calibrated"):
        mlflow.log_params(params)
        mlflow.log_metrics(
            {
                "pr_auc": pr_auc,
                "roc_auc": roc_auc,
                "recall_at_fpr_1_5": recall_1_5,
                "brier_raw": brier_raw,
                "brier_cal": brier_cal,
                **{f"cost_rule_{k}": v for k, v in fin_cost.items()},
                **{f"fixed_05_{k}": v for k, v in fin_fixed.items()},
            }
        )
        mlflow.log_artifact(str(shap_path))
        mlflow.log_artifact(str(calibrator_path))
        mlflow.lightgbm.log_model(model, name="lgbm_model")

    print("\n=== MÉTRICAS TÉCNICAS (TESTE OUT-OF-TIME) ===")
    print(f"PR-AUC:              {pr_auc:.4f}")
    print(f"ROC-AUC:             {roc_auc:.4f}")
    print(f"Recall @ FPR<=1.5%:  {recall_1_5:.2%}")
    print(f"Brier Score (raw):   {brier_raw:.5f}")
    print(f"Brier Score (cal):   {brier_cal:.5f}")

    print("\n=== IMPACTO FINANCEIRO (TESTE OUT-OF-TIME) ===")
    print(f"Prejuízo Baseline (sem modelo): R$ {fin_cost['baseline_cost']:,.2f}")
    print(
        f"[Threshold Fixo 0.5]  Net Savings: R$ {fin_fixed['net_savings']:,.2f} "
        f"| Recall: {fin_fixed['recall']:.2%} | FPR: {fin_fixed['fpr']:.2%}"
    )
    print(
        f"[Regra Custo RFC]     Net Savings: R$ {fin_cost['net_savings']:,.2f} "
        f"| Recall: {fin_cost['recall']:.2%} | FPR: {fin_cost['fpr']:.2%}"
    )


if __name__ == "__main__":
    train_and_evaluate()
