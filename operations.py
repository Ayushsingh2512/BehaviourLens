"""Durable shared limits and webhook outbox."""

import hashlib
import hmac
import json
import math
import os
import time
from typing import Any

import httpx
from prometheus_client import Counter
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session as DatabaseSession

from db import Quota, Record, Session
from providers import allowed, cipher

reservations = Counter("lens_batch_reservations", "Batch reservations", ["result"])
deliveries = Counter("lens_alert_attempts", "Webhook attempts", ["result"])


def estimate(config: dict[str, Any], plan: list[dict[str, Any]]) -> int:
    return math.ceil(
        sum(len(p["prompt"].encode()) + 128 + p["tokens"] for p in plan)
        * config["price"]
    )


def reserve(session: DatabaseSession, project: str, calls: int, micros: int) -> bool:
    """One conditional upsert combines initialization and a cross-worker quota check."""
    max_calls = int(os.getenv("BL_DAILY_CALLS", "30000"))
    max_micros = int(os.getenv("BL_DAILY_MICROUSD", "10000000"))
    if calls > max_calls or micros > max_micros:
        reservations.labels("denied").inc()
        return False
    dialect = session.get_bind().dialect.name
    insert = postgres_insert if dialect == "postgresql" else sqlite_insert
    statement = insert(Quota).values(
        project=project, day=int(time.time() // 86400), calls=calls, micros=micros
    )
    statement = statement.on_conflict_do_update(
        index_elements=[Quota.project, Quota.day],
        set_={"calls": Quota.calls + calls, "micros": Quota.micros + micros},
        where=(Quota.calls + calls <= max_calls)
        & (Quota.micros + micros <= max_micros),
    )
    result = session.execute(statement.returning(Quota.project)).scalar_one_or_none()
    reservations.labels("reserved" if result is not None else "denied").inc()
    return result is not None


def signature(secret: str, timestamp: int, event: str, body: bytes) -> str:
    message = f"{timestamp}.{event}.".encode() + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_signature(
    secret: str,
    timestamp: int,
    event: str,
    body: bytes,
    supplied: str,
    *,
    now: int,
    maximum_age: int = 300,
) -> bool:
    return abs(now - timestamp) <= maximum_age and hmac.compare_digest(
        signature(secret, timestamp, event, body), supplied
    )


def queue_alert(session: DatabaseSession, run: Any) -> None:
    identifier = "alert-" + run.id
    if session.get(Record, identifier):
        return
    hook = session.query(Record).filter_by(project=run.project, kind="hook").first()
    if not hook or not hook.secret or not hook.data.get("signing"):
        return
    session.add(
        Record(
            id=identifier,
            project=run.project,
            kind="alert",
            data={"run": run.id, "attempts": 0},
            secret=hook.secret,
            due=time.time(),
        )
    )


def deliver(identifier: str) -> None:
    now = time.time()
    with Session.begin() as session:
        claimed = session.execute(
            update(Record)
            .where(
                Record.id == identifier,
                Record.kind == "alert",
                Record.due <= now,
                (Record.lease.is_(None)) | (Record.lease < now),
            )
            .values(lease=now + 90)
            .returning(Record.id)
        ).scalar_one_or_none()
        if claimed is None:
            return
        alert = session.get(Record, identifier)
        assert alert is not None
        run = session.get(Record, alert.data["run"])
        assert run is not None
        attempt = alert.data["attempts"] + 1
        alert.data = {**alert.data, "attempts": attempt}
        payload = json.dumps(
            {"id": run.id, "report": run.data["report"]}, separators=(",", ":")
        ).encode()
        encrypted = alert.secret
        if encrypted is None or attempt > 6:
            alert.due = None
            alert.lease = None
            alert.secret = None
            run.data = {**run.data, "delivery": "Webhook failed"}
            return
    try:
        settings = json.loads(cipher().decrypt(encrypted.encode()))
        url, host = allowed(settings["url"], pin=True)
        timestamp = int(time.time())
        with httpx.Client(trust_env=False, timeout=5) as client:
            with client.stream(
                "POST",
                url,
                content=payload,
                extensions={"sni_hostname": host},
                headers={
                    "Host": host,
                    "Content-Type": "application/json",
                    "Idempotency-Key": identifier,
                    "X-BehaviourLens-Timestamp": str(timestamp),
                    "X-BehaviourLens-Signature": signature(
                        settings["key"], timestamp, identifier, payload
                    ),
                },
            ) as response:
                response.raise_for_status()
        state = "Delivered"
    except Exception:
        state = "Webhook failed" if attempt >= 6 else "Retry scheduled"
    with Session.begin() as session:
        alert = session.get(Record, identifier)
        assert alert is not None
        run = session.get(Record, alert.data["run"])
        assert run is not None
        run.data = {**run.data, "delivery": state}
        alert.lease = None
        alert.due = (
            time.time() + 30 * 2 ** (attempt - 1)
            if state == "Retry scheduled"
            else None
        )
        if alert.due is None:
            alert.secret = None
        deliveries.labels(state).inc()


def prune(session: DatabaseSession, now: float) -> None:
    days = int(os.getenv("BL_AUDIT_RETENTION_DAYS", "90"))
    if days > 0:
        session.query(Record).filter(
            Record.created < now - days * 86400,
            Record.kind.in_(("audit", "benchmark", "alert")),
            Record.due.is_(None),
        ).delete(synchronize_session=False)
    session.query(Quota).filter(Quota.day < int(now // 86400) - 7).delete(
        synchronize_session=False
    )
