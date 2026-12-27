from probes import sample, standard


def test_sim():
    suite = standard()
    assert len(set(p["id"] for p in suite)) == 28
    assert sample(suite, "stable", 1) == sample(suite, "recovery", 1)
    assert all("error" in r for r in sample(suite, "outage", 1))


def test_conflicting_semantic_values_are_not_paraphrases(monkeypatch):
    from probes import extract, semantic_conflict

    assert semantic_conflict("Open on Thursday", "Open on Sunday")
    assert semantic_conflict("Refund 25 units", "Refund 50 units")
    assert semantic_conflict("The rule permits refunds", "The rule prohibits refunds")
    assert not semantic_conflict(
        "The workshop happens Thursday", "Thursday is the workshop"
    )
    monkeypatch.setattr("probes.similarity", lambda *_: 0.99)
    scored = extract(
        {
            "id": "p",
            "category": "Semantics",
            "evaluator": "semantic",
            "expected": "Refund 25 units",
        },
        "Refund 50 units",
        1,
        1,
        0,
    )
    assert scored["passed"] == 0 and scored["semantic"] < 0.2
