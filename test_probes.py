from probes import sample, standard


def test_sim():
    suite = standard()
    assert len(set(p["id"] for p in suite)) == 28
    assert sample(suite, "stable", 1) == sample(suite, "recovery", 1)
    assert all("error" in r for r in sample(suite, "outage", 1))
