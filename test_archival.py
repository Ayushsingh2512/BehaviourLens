import time

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from archival import archive_due, read_rows
from db import ArchivedBatch, Base, Batch, Record


def test_archive_preserves_eligible_evidence_and_baselines(tmp_path, monkeypatch):
    monkeypatch.setenv("BL_OBSERVATION_HOT_DAYS", "30")
    engine = create_engine("sqlite:///" + str(tmp_path / "history.db"))
    factory = sessionmaker(engine)
    Base.metadata.create_all(engine)
    now = time.time()
    rows = [{"category": "JSON", "passed": 1}] * 5
    with factory.begin() as session:
        for id, base, done, created in (
            ("ready", "reference", True, 0),
            ("reference", None, True, 0),
            ("unfinished", "reference", False, 0),
            ("recent", "reference", True, now),
        ):
            session.add(
                Record(
                    id=id,
                    project="tenant",
                    kind="run",
                    created=created,
                    data=dict(base=base, done=done, status="CONFIRMED"),
                )
            )
            session.add(Batch(run=id, phase="initial", rows=rows, reserved=5))
    with factory.begin() as session:
        assert archive_due(session, now) == 1
        assert archive_due(session, now) == 0
    with factory.begin() as session:
        archive = session.get(ArchivedBatch, ("ready", "initial"))
        ready = session.get(Batch, ("ready", "initial"))
        assert archive.count == 5 and ready.rows == []
        assert read_rows(session, ready) == rows
        for id in ("reference", "unfinished", "recent"):
            assert session.get(Batch, (id, "initial")).rows == rows
