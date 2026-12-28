from math import comb

import pytest
from scipy.stats import ks_2samp, ttest_ind

from detector import compare as legacy_compare
from reliability import compare_groups
from validate import metrics


def test_fisher_uses_actual_success_and_failure_counts():
    def panel(passed, failed, latency):
        return [
            dict(
                id="a",
                category="Instructions",
                passed=score,
                refusal=0,
                semantic=None,
                polite=0,
                lines=1,
                tokens=5,
                latency=latency,
            )
            for score in [1] * passed + [0] * failed
        ]

    first, second = panel(12, 0, 100), panel(0, 15, 300)
    tests = {row["metric"]: row for row in legacy_compare(first, second)["tests"]}
    assert tests["passed"]["p"] == pytest.approx(1 / comb(27, 12))
    assert tests["passed"]["effect"] == -1
    assert tests["passed"]["js"] == pytest.approx(1)
    assert tests["latency"]["p"] == pytest.approx(
        ks_2samp([100] * 12, [300] * 15).pvalue
    )


def test_runtime_welch_reference_with_imbalance_and_zero_variance():
    key = "Instructions", "behavior"
    a = [0.0, 0.5, 1.0, 1.0, 0.5, 0.5, 1.0, 1.0]
    b = [0.0, 0.5, 1.0, 0.5, 1.0] * 4
    expected = ttest_ind(b, a, equal_var=False)
    actual = compare_groups({key: a}, {key: b})["tests"][0]
    assert actual["p"] == pytest.approx(expected.pvalue)
    ci = expected.confidence_interval()
    assert actual["ci"] == pytest.approx([ci.low, ci.high])
    assert compare_groups({key: [1] * 7}, {key: [1] * 99})["status"] == "INCONCLUSIVE"
    same = compare_groups({key: [1] * 8}, {key: [1] * 25})["tests"][0]
    assert same["p"] == 1 and same["effect"] == 0


def test_early_positive_alarm_not_in_negative_episode_denominator():
    shared = dict(
        status="CONFIRMED",
        inconclusive_looks=0,
        baseline_calls=40,
        screen_calls=20,
        confirm_calls=20,
        estimated_usd=0,
    )
    rows = [
        dict(shared, scenario="substantial", alarm_look=2),
        dict(shared, scenario="substantial", alarm_look=3),
        dict(shared, scenario="stable", alarm_look=None, status="HEALTHY"),
    ]
    report = metrics(rows)
    assert report["confusion"] == dict(tp=1, fp=0, tn=1, fn=1)
    assert report["early_positive_alerts"] == 1
    assert report["fpr"]["value"] == 0 and report["fpr"]["denominator"] == 1
    assert report["precision"]["value"] == 0.5
    assert report["f1"]["value"] == 0.5
    assert metrics([])["mean_calls"] is None
