import uuid
from datetime import datetime, timedelta

import numpy as np

from fraud_mlops.generator.entities import CardProfile, MerchantProfile
from fraud_mlops.schemas.transaction import LabeledTransaction


def build_tx(
    card: CardProfile,
    merchant: MerchantProfile,
    amount,
    ts: datetime,
    is_fraud,
    fraud_type,
    rng: np.random.Generator,
) -> LabeledTransaction:
    return LabeledTransaction(
        transaction_id=str(uuid.UUID(bytes=rng.bytes(16))),
        card_id=card.card_id,
        user_id=card.user_id,
        merchant_id=merchant.merchant_id,
        amount=amount,
        timestamp=ts,
        lat=merchant.lat,
        lon=merchant.lon,
        country=merchant.country,
        card_country=card.card_country,
        mcc=merchant.mcc,
        is_fraud=is_fraud,
        fraud_type=fraud_type,
    )


def generate_legit_transaction(
    card, domestic_merchants, foreign_merchants, ts, rng
) -> LabeledTransaction:
    amount = round(float(rng.lognormal(mean=np.log(card.avg_ticket), sigma=0.4)), 2)
    if rng.random() < 0.97:
        merchant = domestic_merchants[int(rng.integers(0, len(domestic_merchants)))]
    else:
        merchant = foreign_merchants[int(rng.integers(0, len(foreign_merchants)))]
        amount = round(amount * rng.uniform(2.0, 5.0), 2)
    return build_tx(card, merchant, amount, ts, 0, None, rng)


def generate_card_testing_attack(
    card, merchants, start_ts, rng
) -> list[LabeledTransaction]:
    attack_list = []
    ts = start_ts
    merchant = merchants[int(rng.integers(0, len(merchants)))]
    for n_attemps in range(int(rng.integers(3, 13))):
        ts += timedelta(seconds=int(rng.integers(6, 13)))
        amount = round(float(rng.uniform(5.0, 35.0)), 2)
        attack_list.append(build_tx(card, merchant, amount, ts, 1, "card_testing", rng))

    return attack_list


def generate_impossible_travel(
    card, domestic_merchants, foreign_merchants, start_ts, rng
) -> list[LabeledTransaction]:
    it_list = []
    amount = round(float(rng.lognormal(mean=np.log(card.avg_ticket), sigma=0.4)), 2)

    merchant = domestic_merchants[int(rng.integers(0, len(domestic_merchants)))]
    it_list.append(build_tx(card, merchant, amount, start_ts, 0, None, rng))
    merchant = foreign_merchants[int(rng.integers(0, len(foreign_merchants)))]
    it_list.append(
        build_tx(
            card,
            merchant,
            round(amount * rng.integers(2, 6), 2),
            start_ts + timedelta(minutes=int(rng.integers(5, 20))),
            1,
            "impossible_travel",
            rng,
        )
    )
    return it_list


def generate_high_ticket_anomaly(
    card, foreign_merchants, domestic_merchants, ts, rng
) -> LabeledTransaction:
    amount = round(float(card.avg_ticket * rng.uniform(8.0, 15.0)), 2)

    ts = ts.replace(hour=int(rng.integers(0, 5)))
    if rng.random() < 0.60:
        merchant = foreign_merchants[int(rng.integers(0, len(foreign_merchants)))]
    else:
        merchant = domestic_merchants[int(rng.integers(0, len(domestic_merchants)))]
    return build_tx(card, merchant, amount, ts, 1, "high_ticket_anomaly", rng)


def generate_subtle_fraud(card, domestic_merchants, ts, rng) -> LabeledTransaction:
    return build_tx(
        card,
        domestic_merchants[int(rng.integers(0, len(domestic_merchants)))],
        round(card.avg_ticket * rng.uniform(1.5, 3.0), 2),
        ts,
        1,
        "subtle_fraud",
        rng,
    )
