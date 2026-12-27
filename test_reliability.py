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


def test_adaptive_plan_uses_variance_and_honors_caps(tmp_path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from db import Base, Batch, Record
    from probes import standard
    from workflow import fits, plan_for, sampling_plan

    engine = create_engine("sqlite:///" + str(tmp_path / "adaptive.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    probe = next(p for p in standard() if p["category"] == "JSON")
    with factory.begin() as session:
        session.add_all(
            [
                Record(
                    id="suite", project="tenant", kind="suite", data={"probes": [probe]}
                ),
                Record(id="baseline", project="tenant", kind="run", data={}),
                Record(
                    id="r",
                    project="tenant",
                    kind="run",
                    data={
                        "suite": "suite",
                        "config": {
                            "limit": 30,
                            "budget": 10,
                            "price": 0,
                            "adaptive_sampling": True,
                        },
                    },
                ),
                Batch(
                    run="baseline",
                    phase="initial",
                    reserved=20,
                    rows=[
                        {
                            "category": "JSON",
                            "block": index,
                            "passed": index % 2,
                            "latency": 150,
                        }
                        for index in range(10)
                    ],
                ),
            ]
        )
        run = session.scalars(select(Record).where(Record.id == "r")).one()
        baseline = session.get(Record, "baseline")
        sizes = sampling_plan(session, run, baseline)
        assert sizes == {"JSON": 15}
        assert fits(run.data["config"], plan_for(session, run, sizes))
        run.data["config"]["limit"] = 10
        assert sampling_plan(session, run, baseline) == {}
