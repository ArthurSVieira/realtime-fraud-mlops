import time
from datetime import UTC, datetime

import numpy as np
from confluent_kafka import Producer

from fraud_mlops.generator.entities import create_cards, create_merchants
from fraud_mlops.generator.simulator import (
    generate_card_testing_attack,
    generate_high_ticket_anomaly,
    generate_impossible_travel,
    generate_legit_transaction,
    generate_subtle_fraud,
)


def delivery_report(err, msg) -> None:
    if err is not None:
        print(f"[ERRO] Falha ao entregar mensagem: {err}")


def run_producer(
    bootstrap_servers: str = "localhost:9092",
    topic: str = "transactions.raw",
    tps: float = 100.0,
    max_events: int | None = None,
    seed: int = 42,
) -> None:

    rng = np.random.default_rng(seed)

    producer = Producer({"bootstrap.servers": bootstrap_servers})
    cards = create_cards(1000, rng)
    merchants = create_merchants(300, rng)
    countries = {c.card_country for c in cards}
    domestic_by_country = {
        c: [m for m in merchants if m.country == c] for c in countries
    }
    foreign_by_country = {
        c: [m for m in merchants if m.country != c] for c in countries
    }
    sent = 0

    try:
        while max_events is None or sent < max_events:
            now = datetime.now(UTC)
            card = cards[int(rng.integers(0, len(cards)))]
            domestic = domestic_by_country[card.card_country]
            foreign = foreign_by_country[card.card_country]
            if not domestic:
                domestic = merchants
            roll = rng.random()
            if roll < 0.990:
                txs = [generate_legit_transaction(card, domestic, foreign, now, rng)]
            elif roll < 0.991:
                txs = generate_card_testing_attack(card, merchants, now, rng)
            elif roll < 0.994:
                txs = generate_impossible_travel(card, domestic, foreign, now, rng)
            elif roll < 0.997:
                txs = [generate_high_ticket_anomaly(card, foreign, domestic, now, rng)]
            else:
                txs = [generate_subtle_fraud(card, domestic, now, rng)]

            for tx in txs:
                producer.produce(
                    topic=topic,
                    key=tx.card_id.encode("utf-8"),
                    value=tx.model_dump_json().encode("utf-8"),
                    callback=delivery_report,
                )
                producer.poll(0)
                time.sleep(1.0 / tps)
                sent += 1

    except KeyboardInterrupt:
        print("Produtor interropido pelo usuario")

    finally:
        producer.flush()
        print(f"Produtor finalizado. Total enviado: {sent}")


if __name__ == "__main__":
    run_producer(tps=10.0, max_events=50)
