from pathlib import Path

import duckdb
import pandas as pd


def build_offline_features(
    input_path: Path = Path("data/raw/transactions.parquet"),
    output_path: Path = Path("data/processed/features_offline.parquet"),
) -> pd.DataFrame:
    con = duckdb.connect()

    query = f"""
    WITH step1 AS (
        SELECT
            *,
            COUNT(*) OVER (
                PARTITION BY card_id
                ORDER BY timestamp
                RANGE BETWEEN INTERVAL 5 MINUTE PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING
            ) AS tx_count_5m,

            COALESCE(SUM(amount) OVER (
                PARTITION BY card_id
                ORDER BY timestamp
                RANGE BETWEEN INTERVAL 1 HOUR PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING
            ), 0.0) AS amount_sum_1h,

            COALESCE(AVG(amount) OVER (
                PARTITION BY card_id
                ORDER BY timestamp
                RANGE BETWEEN INTERVAL 30 DAY PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING
            ), amount) AS avg_ticket_30d,

            COALESCE(AVG(CASE WHEN country != card_country THEN 1.0 ELSE 0.0 END) OVER (
                PARTITION BY card_id
                ORDER BY timestamp
                RANGE BETWEEN INTERVAL 30 DAY PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING
            ), 0.0) AS foreign_tx_ratio_30d,

            LAG(lat) OVER (PARTITION BY card_id ORDER BY timestamp) AS prev_lat,
            LAG(lon) OVER (PARTITION BY card_id ORDER BY timestamp) AS prev_lon,
            LAG(timestamp) OVER (PARTITION BY card_id ORDER BY timestamp) AS prev_ts
        FROM read_parquet('{input_path}')
    ),
    step2 AS (
        SELECT
            *,
            CASE
                WHEN prev_lat IS NULL THEN 0.0
                ELSE 6371.0 * 2.0 * ASIN(SQRT(
                    POWER(SIN(RADIANS(lat - prev_lat) / 2.0), 2) +
                    COS(RADIANS(prev_lat)) * COS(RADIANS(lat)) *
                    POWER(SIN(RADIANS(lon - prev_lon) / 2.0), 2)
                ))
            END AS dist_from_last_tx_km,

            CASE
                WHEN prev_ts IS NULL THEN NULL
                ELSE EPOCH(timestamp - prev_ts) / 3600.0
            END AS time_diff_hours
        FROM step1
    )
    SELECT
        * EXCLUDE (prev_lat, prev_lon, prev_ts, time_diff_hours),
        CASE
            WHEN time_diff_hours IS NULL THEN 0.0
            ELSE dist_from_last_tx_km / GREATEST(time_diff_hours, 1.0 / 3600.0)
        END AS speed_kmh,
        amount / GREATEST(avg_ticket_30d, 1.0) AS amount_to_avg_ticket_ratio,
        CASE WHEN country != card_country THEN 1 ELSE 0 END AS is_different_country,
        CASE WHEN mcc = '3291' THEN 1 ELSE 0 END AS is_ecommerce,
        SIN(2 * PI() * (EXTRACT(HOUR FROM timestamp) + EXTRACT(MINUTE FROM timestamp) / 60.0) / 24.0) AS hour_sin,
        COS(2 * PI() * (EXTRACT(HOUR FROM timestamp) + EXTRACT(MINUTE FROM timestamp) / 60.0) / 24.0) AS hour_cos
    FROM step2
    ORDER BY timestamp
    """

    df = con.execute(query).df()
    con.close()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    return df


if __name__ == "__main__":
    df = build_offline_features()
    print(f"Shape final: {df.shape}")
    print(f"Nulos nas features:\n{df.isna().sum()[df.isna().sum() > 0]}")
    print("\nMédia de tx_count_5m e speed_kmh por fraud_type:")
    print(
        df.groupby("fraud_type", dropna=False)[
            ["tx_count_5m", "speed_kmh", "amount_to_avg_ticket_ratio"]
        ].mean()
    )
