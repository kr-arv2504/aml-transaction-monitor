import pandas as pd
import pytest

from src.generate_data import generate
from src.run_history import compare_runs, frames_sha256, load_snapshot, save_snapshot


def test_snapshot_round_trip_and_hash_validation(tmp_path):
    frames = generate(n_customers=30, n_accounts=40, n_transactions=1000, seed=12)
    snapshot = tmp_path / "snapshot"
    manifest = save_snapshot(frames, snapshot, {"seed": 12})

    loaded, loaded_manifest = load_snapshot(snapshot)
    assert loaded_manifest == manifest
    assert frames_sha256(loaded) == manifest["dataset_sha256"]
    for table in frames:
        pd.testing.assert_frame_equal(loaded[table], frames[table], check_dtype=False)

    with (snapshot / "customers.csv").open("a", encoding="utf-8") as file:
        file.write("tampered,row\n")
    with pytest.raises(ValueError, match="hash"):
        load_snapshot(snapshot)


def test_compare_runs_reports_alert_delta_config_and_evidence_gaps():
    baseline = {
        "run_id": "before",
        "dataset_sha256": "same",
        "config": {"rules": {"velocity": {"multiplier": 5}}},
        "summary": {
            "alert_total": 10,
            "alerts_by_rule": {"velocity": 10},
            "alerts_by_customer_profile": [
                {"segment": "retail", "country": "PL", "risk_category": "low", "alerts": 10}],
            "transactions_by_customer_profile": [
                {"segment": "retail", "country": "PL", "risk_category": "low", "transactions": 95}],
            "raw_transactions": 100,
            "clean_transactions": 95,
            "dq_violations_total": 5,
            "dq_violations_by_check": {"bad_amount": 5},
            "customers_by_segment": {"retail": 8},
            "customers_by_country": {"PL": 8},
            "customers_by_risk_category": {"low": 8},
        },
    }
    current = {
        "run_id": "after",
        "dataset_sha256": "same",
        "config": {"rules": {"velocity": {"multiplier": 4}}},
        "summary": {
            "alert_total": 12,
            "alerts_by_rule": {"velocity": 12},
            "alerts_by_customer_profile": [
                {"segment": "retail", "country": "PL", "risk_category": "low", "alerts": 12}],
            "transactions_by_customer_profile": [
                {"segment": "retail", "country": "PL", "risk_category": "low", "transactions": 95}],
            "raw_transactions": 100,
            "clean_transactions": 95,
            "dq_violations_total": 5,
            "dq_violations_by_check": {"bad_amount": 5},
            "customers_by_segment": {"retail": 8},
            "customers_by_country": {"PL": 8},
            "customers_by_risk_category": {"low": 8},
        },
    }

    comparison = compare_runs(baseline, current)
    assert comparison["alerts"]["change"] == 2
    assert comparison["alerts"]["change_percent"] == 20.0
    assert comparison["transactions"]["dataset_identical"] is True
    assert comparison["configuration_changes"] == [
        {"parameter": "rules.velocity.multiplier", "before": 5, "after": 4}]
    assert comparison["not_available_in_this_demo"]