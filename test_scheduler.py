import time

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import jobs
from db import Base, Record
from probes import standard
from reliability import LOOKS
from workflow import enqueue, investigate


def test_scheduler_dispatch_and_lease_recovery(tmp_path, monkeypatch):
    import workflow

    engine = create_engine("sqlite:///" + str(tmp_path / "scheduler.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    for module in (jobs, workflow):
        monkeypatch.setattr(module, "Session", factory)
    monkeypatch.setattr(workflow, "url", "sqlite://")
    monkeypatch.setenv("BL_CHECKPOINT", str(tmp_path / "graph.db"))
    monkeypatch.setattr(jobs, "broker", None)
    with factory.begin() as session:
        suite = Record(
            id="suite", project="p", kind="suite", data={"probes": standard()}
        )
        endpoint = Record(
            id="endpoint",
            project="p",
            kind="endpoint",
            data=dict(
                model="sim",
                step=0,
                provider="Simulator",
                limit=1200,
                budget=1,
                price=0,
                mode="stable",
                interval=60,
            ),
        )
        session.add_all([suite, endpoint])
        session.flush()
        baseline = enqueue(session, endpoint, suite)
    investigate(baseline)
    with factory.begin() as session:
        base = session.get(Record, baseline)
        assert base.data["status"] == "HEALTHY"
        endpoint = session.get(Record, "endpoint")
        endpoint.due = time.time() - 1
        endpoint.data = {
            **endpoint.data,
            "suite": "suite",
            "base": baseline,
            "mode": "outage",
        }
    jobs.tick.run()
    jobs.tick.run()
    with factory.begin() as session:
        runs = session.query(Record).filter_by(kind="run").all()
        assert len(runs) == 2
        monitor = next(run for run in runs if run.id != baseline)
        assert monitor.data["status"] == "OPERATIONAL_DEGRADATION"
        base = session.get(Record, baseline)
        base.data = {**base.data, "looks_used": LOOKS}
        endpoint = session.get(Record, "endpoint")
        endpoint.due = 0
    jobs.tick.run()
    with factory.begin() as session:
        last = (
            session.query(Record)
            .filter_by(kind="run")
            .order_by(Record.created.desc())
            .first()
        )
        assert last.data["status"] == "INCONCLUSIVE"
        assert last.data["look"] == LOOKS + 1
        assert "Sequential" in last.data["insufficient_reason"]
