import pandas as pd

from src.generate_data import generate

SMALL = dict(n_customers=50, n_accounts=80, n_transactions=2000)


def test_same_seed_gives_identical_data():
    first, second = generate(**SMALL, seed=1), generate(**SMALL, seed=1)
    for table in first:
        pd.testing.assert_frame_equal(first[table], second[table])


def test_different_seed_gives_different_data():
    assert not generate(**SMALL, seed=1)["transactions"].equals(generate(**SMALL, seed=2)["transactions"])


def test_labels_are_kept_out_of_transactions():
    data = generate(**SMALL, seed=1)
    assert "scenario" not in data["transactions"].columns
    assert set(data["injected_label"]["scenario"]) == {
        "structuring", "velocity", "pass_through", "dormant_reactivation"}
