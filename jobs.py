import os
import time

from celery import Celery

from archival import archive_due
from db import Record, Session
from operations import deliver, prune
from workflow import enqueue, investigate

broker = os.getenv("REDIS_URL")
app = Celery("lens", broker=broker or "memory://")
app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    beat_schedule={"dispatch": {"task": "jobs.tick", "schedule": 10.0}},
)
run_task = app.task(name="jobs.investigate")(investigate)
alert_task = app.task(name="jobs.deliver")(deliver)


@app.task(name="jobs.tick")
def tick():
    now = time.time()
    with Session.begin() as s:
        for e in (
            s.query(Record)
            .filter(Record.kind == "endpoint", Record.due <= now)
            .with_for_update(skip_locked=True)
        ):
            d = e.data
            e.due = now + d["interval"] * 60
            if not any(
                x.data["endpoint"] == e.id
                for x in s.query(Record).filter(
                    Record.kind == "run",
                    Record.project == e.project,
                    Record.lease.is_not(None),
                )
            ):
                enqueue(s, e, s.get(Record, d["suite"]), d["base"])
        ids = [
            x.id
            for x in s.query(Record)
            .filter(
                Record.kind == "run",
                Record.lease < now,
                Record.data["config"]["campaign"].as_string().is_(None),
            )
            .limit(20)
        ]
        alerts = [
            r.id
            for r in s.query(Record)
            .filter(
                Record.kind == "alert",
                Record.due <= now,
                (Record.lease.is_(None)) | (Record.lease < now),
            )
            .limit(20)
        ]
        prune(s, now)
        archive_due(s, now)
    for identifier in alerts:
        if broker:
            alert_task.delay(identifier)
        else:
            deliver(identifier)
    for rid in ids:
        if broker:
            run_task.delay(rid)
        else:
            try:
                investigate(rid)
            except RuntimeError:
                pass
