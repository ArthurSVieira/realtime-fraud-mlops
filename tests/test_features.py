from datetime import UTC, datetime

import pandas as pd
import pytest

from fraud_mlops.features.offline import build_offline_features


def test_offline_features_no_data_leakage(tmp_path):
    raw_df = pd.DataFrame(
        [
            {
                "transaction_id": "tx_1",
                "card_id": "card_1",
                "user_id": "user_1",
                "merchant_id": "m_1",
                "amount": 50.0,
                "timestamp": datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC),
                "lat": -23.55,
                "lon": -46.63,
                "country": "BR",
                "card_country": "BR",
                "mcc": "5411",
                "is_fraud": 0,
                "fraud_type": None,
            },
            {
                "transaction_id": "tx_2",
                "card_id": "card_1",
                "user_id": "user_1",
                "merchant_id": "m_1",
                "amount": 100.0,
                "timestamp": datetime(2026, 1, 1, 10, 2, 0, tzinfo=UTC),
                "lat": -23.55,
                "lon": -46.63,
                "country": "BR",
                "card_country": "BR",
                "mcc": "5411",
                "is_fraud": 0,
                "fraud_type": None,
            },
            {
                "transaction_id": "tx_3",
                "card_id": "card_1",
                "user_id": "user_1",
                "merchant_id": "m_2",
                "amount": 5000.0,
                "timestamp": datetime(2026, 1, 1, 10, 4, 0, tzinfo=UTC),
                "lat": 48.85,
                "lon": 2.35,
                "country": "FR",
                "card_country": "BR",
                "mcc": "3291",
                "is_fraud": 1,
                "fraud_type": "impossible_travel",
            },
        ]
    )

    raw_path = tmp_path / "raw.parquet"
    out_path = tmp_path / "features.parquet"
    raw_df.to_parquet(raw_path, index=False)

    df = build_offline_features(raw_path, out_path)

    assert df["tx_count_5m"].iloc[0] == 0
    assert df["amount_sum_1h"].iloc[0] == pytest.approx(0.0)


    assert df["tx_count_5m"].iloc[1] == 1
    assert df["amount_sum_1h"].iloc[1] == pytest.approx(50.0)


    assert df["tx_count_5m"].iloc[2] == 2
    assert df["amount_sum_1h"].iloc[2] == pytest.approx(150.0)
    assert df["is_different_country"].iloc[2] == 1
    assert df["is_ecommerce"].iloc[2] == 1
    assert df["speed_kmh"].iloc[2] > 10000

 
