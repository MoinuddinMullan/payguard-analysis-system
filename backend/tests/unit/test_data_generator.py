from app.data_gen.generator import dataset_fingerprint, generate_demo_transactions


def test_generator_is_repeatable_and_has_independent_status_and_label() -> None:
    first = generate_demo_transactions(size=1000, days=30, seed=42, end_date="2026-12-09")
    second = generate_demo_transactions(size=1000, days=30, seed=42, end_date="2026-12-09")

    assert dataset_fingerprint(first) == dataset_fingerprint(second)
    assert first["is_fraud"].notna().all()
    assert first.loc[first["transaction_status"] != "FAILED", "failure_reason"].isna().all()

    failed_fraud = first.loc[first["transaction_status"] == "FAILED", "is_fraud"].mean()
    success_fraud = first.loc[first["transaction_status"] == "SUCCESS", "is_fraud"].mean()
    assert 0.005 <= failed_fraud <= 0.05
    assert 0.005 <= success_fraud <= 0.05
