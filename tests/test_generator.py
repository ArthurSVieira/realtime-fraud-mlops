from fraud_mlops.generator.batch import generate_batch_dataset


def test_batch_generator_creates_sorted_parquet(tmp_path):
    out = tmp_path / "test_tx.parquet"
    df = generate_batch_dataset(
        n_events=500, n_cards=50, n_merchants=100, seed=42, output_path=out
    )
    assert out.exists()
    assert df["timestamp"].is_monotonic_increasing
