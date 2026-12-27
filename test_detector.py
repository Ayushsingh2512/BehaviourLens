from detector import classify, compare
from probes import sample, standard


def test_comparison():
    s = standard()
    b = sample(s, "stable", 1)
    assert compare(b, sample(s, "stable", 2))["status"] == "HEALTHY"
    assert compare(b, b, False)["status"] == "CONFIG_CHANGED"
    assert compare(b, b[:4])["status"] == "INCONCLUSIVE"
    assert compare(b, sample(s, "outage", 2))["status"] == "OPERATIONAL_DEGRADATION"
    for mode in ["reasoning", "json", "semantic", "refusal", "latency"]:
        a, c = [compare(b, sample(s, mode, i)) for i in (2, 3)]
        assert a["status"] == "CANDIDATE"
        assert classify(a, c) == (
            "OPERATIONAL_DEGRADATION" if mode == "latency" else "CONFIRMED"
        )
