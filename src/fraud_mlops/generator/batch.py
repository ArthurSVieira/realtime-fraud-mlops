from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from fraud_mlops.generator.entities import create_cards, create_merchants
from fraud_mlops.generator.simulator import (
    generate_card_testing_attack,
    generate_high_ticket_anomaly,
    generate_impossible_travel,
    generate_legit_transaction,
    generate_subtle_fraud,
)


def generate_batch_dataset(
    n_events: int = 100_000,
    n_cards: int = 1_000,
    n_merchants: int = 300,
    seed: int = 42,
    output_path: Path = Path("data/raw/transactions.parquet"),
) -> pd.DataFrame:

    rng = np.random.default_rng(seed)
    cards = create_cards(n_cards, rng)
    merchants = create_merchants(n_merchants, rng)

    countries = {c.card_country for c in cards}
    domestic_by_country = {
        c: [m for m in merchants if m.country == c] for c in countries
    }
    foreign_by_country = {
        c: [m for m in merchants if m.country != c] for c in countries
    }

    start_date = datetime(2026, 1, 1, tzinfo=UTC)
    total_seconds = 90 * 24 * 3600

    transactions = []
    for _ in range(n_events):
        card = cards[int(rng.integers(0, len(cards)))]
        domestic = domestic_by_country[card.card_country]
        foreign = foreign_by_country[card.card_country]
        if not domestic:
            domestic = merchants

        ts = start_date + timedelta(seconds=int(rng.integers(0, total_seconds)))
        roll = rng.random()
        if roll < 0.990:
            tx = generate_legit_transaction(card, domestic, foreign, ts, rng)
            transactions.append(tx)
        elif roll < 0.991:
            txs = generate_card_testing_attack(card, merchants, ts, rng)
            transactions.extend(txs)
        elif roll < 0.994:
            txs = generate_impossible_travel(card, domestic, foreign, ts, rng)
            transactions.extend(txs)
        elif roll < 0.997:
            tx = generate_high_ticket_anomaly(card, foreign, domestic, ts, rng)
            transactions.append(tx)
        else:
            tx = generate_subtle_fraud(card, domestic, ts, rng)
            transactions.append(tx)

    df = pd.DataFrame([tx.model_dump() for tx in transactions])
    df = df.sort_values("timestamp").reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)

    return df


if __name__ == "__main__":
    df = generate_batch_dataset()
    print(f"Total de transações: {len(df):,}")
    print(f"Taxa de fraude: {df['is_fraud'].mean():.2%}")
    print("\nDistribuição por fraud_type:")
    print(df["fraud_type"].value_counts(dropna=False))
