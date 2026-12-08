import numpy as np
import pytest

from fraud_mlops.training.metrics import (
    compute_financial_metrics,
    predict_by_expected_cost,
)


def test_predict_by_expected_cost_respects_amount():
    probs = np.array([0.07, 0.07])
    amounts = np.array([30.0, 3000.0])

    preds = predict_by_expected_cost(probs, amounts)

    assert list(preds) == [0, 1]


def test_compute_financial_metrics():
    y_true = np.array([1, 1, 0, 0])
    y_pred = np.array([1, 0, 1, 0])
    amounts = np.array([1000.0, 100.0, 200.0, 50.0])

    m = compute_financial_metrics(y_true, y_pred, amounts)

    assert m["baseline_cost"] == pytest.approx(1240)
    assert m["fn_cost"] == pytest.approx(170)
    assert m["fp_cost"] == pytest.approx(20)
    assert m["net_savings"] == pytest.approx(1050)
    assert m["fpr"] == pytest.approx(0.5)
