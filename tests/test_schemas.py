from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from fraud_mlops.schemas.transaction import LabeledTransaction, RawTransaction


@pytest.fixture
def valid_payload() -> dict:
    return {
        "transaction_id": "00001",
        "amount": 15.45,
        "card_id": "1024",
        "user_id": "2003",
        "merchant_id": "2003",
        "timestamp": datetime.now(UTC),
        "lat": 45.4,
        "lon": -134.3,
        "country": "br",
        "card_country": "rs",
        "mcc": "1234",
    }


def valid_labeled_payload() -> dict:
    return {
        "transaction_id": "00001",
        "amount": 15.45,
        "card_id": "1024",
        "user_id": "2003",
        "merchant_id": "2003",
        "timestamp": datetime.now(UTC),
        "lat": 45.4,
        "lon": -134.3,
        "country": "br",
        "card_country": "rs",
        "mcc": "1234",
        "is_fraud": 1,
        "fraud_type": "rapid_fire",
    }


def test_raw_transaction_valid(valid_payload: dict):
    valid_payload["country"] = "br"
    tx = RawTransaction(**valid_payload)
    assert tx.country == "BR"


def test_raw_transaction_rejects_negative_amount(valid_payload: dict):
    valid_payload["amount"] = -10.0
    with pytest.raises(ValidationError):
        RawTransaction(**valid_payload)


def test_raw_transaction_rejects_wrong_timestamp(valid_payload: dict):
    valid_payload["timestamp"] = datetime.now()
    with pytest.raises(ValidationError):
        RawTransaction(**valid_payload)


def test_labeled_transaction_valid(valid_payload: dict):
    valid_payload["is_fraud"] = 0
    tx = LabeledTransaction(**valid_payload)
    assert tx.is_fraud == 0
    assert tx.fraud_type is None


def test_labeled_transaction_rejects_invalid_fraud(valid_payload: dict):
    valid_payload["is_fraud"] = 3
    with pytest.raises(ValidationError):
        LabeledTransaction(**valid_payload)
