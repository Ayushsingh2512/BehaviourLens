import numpy as np

from reliability import (
    LOOKS,
    Policy,
    classify,
    compare_groups,
    desired_blocks,
    observations,
)


def test_blocks_drop_partial_families_and_median_limits_outlier():
    rows = [
        {"category": "JSON", "block": 0, "passed": 1, "latency": elapsed}
        for elapsed in (100, 110, 100000)
    ]
    rows.extend(
        [
            {"category": "JSON", "block": 1, "passed": 1, "latency": 105},
            {"category": "JSON", "block": 1, "error": "timeout"},
        ]
    )
    panel = observations(rows)
    assert panel["JSON", "behavior"] == [1.0]
    assert np.isclose(panel["JSON", "latency"][0], np.log1p(110))


def test_spending_and_counts_are_explicit():
    reference = {("JSON", "behavior"): [1.0] * 12, ("Tone", "behavior"): [0.9] * 12}
    current = {**reference, ("JSON", "behavior"): [0.2] * 12}
    first = compare_groups(reference, current)
    assert first["alpha"] == 0.05 / LOOKS
    assert first["signals"][0]["simultaneous_ci"][1] < 0
    assert first["signals"][0]["n_current"] == 12
    second = compare_groups(reference, current, confirmation=True)
    assert second["alpha"] == 0.05
    assert classify(first, second) == "CONFIRMED"
    opposite = compare_groups(current, reference, confirmation=True)
    assert classify(first, opposite) == "INCONCLUSIVE"


def test_power_plan_and_insufficient_data():
    low = {("JSON", "behavior"): [0.95] * 10}
    high = {("JSON", "behavior"): [0.0, 1.0] * 5}
    assert desired_blocks(high)["JSON"] > desired_blocks(low)["JSON"]
    assert desired_blocks(high, Policy(adaptive=False)) == {}
    assert (
        compare_groups(low, {("JSON", "behavior"): [0.95] * 7})["status"]
        == "INCONCLUSIVE"
    )
    assert compare_groups(high, high)["status"] == "INCONCLUSIVE"
