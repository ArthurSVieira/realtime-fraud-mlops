import numpy as np
from sklearn.metrics import roc_curve


def predict_by_expected_cost(probs: np.ndarray, amounts: np.ndarray) -> np.ndarray:
    expected_fn_cost = probs * (amounts + 70)
    expected_fp_cost = (1.0 - probs) * (0.05 * amounts + 10)
    return (expected_fn_cost > expected_fp_cost).astype(int)


def compute_financial_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, amounts: np.ndarray
) -> dict[str, float]:
    fraud_mask = y_true == 1
    legit_mask = y_true == 0
    fn_mask = (y_true == 1) & (y_pred == 0)
    fp_mask = (y_true == 0) & (y_pred == 1)
    tp_mask = (y_true == 1) & (y_pred == 1)

    baseline_cost = float((amounts[fraud_mask] + 70.0).sum())
    fn_cost = float((amounts[fn_mask] + 70.0).sum())
    fp_cost = float((0.05 * amounts[fp_mask] + 10.0).sum())
    total_cost = fn_cost + fp_cost
    net_savings = baseline_cost - total_cost

    result = {
        "baseline_cost": baseline_cost,
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
        "total_cost": total_cost,
        "net_savings": net_savings,
        "fpr": float(fp_mask.sum() / legit_mask.sum()),
        "recall": float(tp_mask.sum() / fraud_mask.sum()),
        "precision": float(tp_mask.sum() / (tp_mask.sum() + fp_mask.sum())),
    }

    return result


def recall_at_max_fpr(
    y_true: np.ndarray, probs: np.ndarray, max_fpr: float = 0.015
) -> float:
    fpr, tpr, _ = roc_curve(y_true, probs)
    valid = tpr[fpr <= max_fpr]
    return float(valid.max()) if len(valid) > 0 else 0.0
