"""Move completed monitoring payloads into an in-database compressed archive."""

import gzip
import json
import os
import time
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from db import ArchivedBatch, Batch, Record


def read_rows(session: Session, batch: Batch) -> list[dict[str, Any]]:
    archived = (
        session.get(ArchivedBatch, (batch.run, batch.phase)) if not batch.rows else None
    )
    return json.loads(gzip.decompress(archived.payload)) if archived else batch.rows


def archive_due(session: Session, now: float) -> int:
    days = int(os.getenv("BL_OBSERVATION_HOT_DAYS", "30"))
    if days <= 0:
        return 0
    statement = (
        select(Batch)
        .join(Record, Record.id == Batch.run)
        .outerjoin(
            ArchivedBatch,
            and_(ArchivedBatch.run == Batch.run, ArchivedBatch.phase == Batch.phase),
        )
        .where(
            Record.kind == "run",
            Record.created < now - days * 86400,
            Record.lease.is_(None),
            Record.data["done"].as_boolean().is_(True),
            Record.data["base"].as_string().is_not(None),
            or_(
                Record.data["status"].as_string() != "QUEUED",
                Record.data["status"].is_(None),
            ),
            ArchivedBatch.run.is_(None),
        )
        .order_by(Record.created, Batch.run, Batch.phase)
        .limit(50)
        .with_for_update(of=Batch, skip_locked=True)
    )
    count = 0
    for batch in session.scalars(statement):
        if not batch.rows:
            continue
        payload = gzip.compress(
            json.dumps(batch.rows, separators=(",", ":")).encode(), mtime=0
        )
        session.add(
            ArchivedBatch(
                run=batch.run,
                phase=batch.phase,
                payload=payload,
                count=len(batch.rows),
                archived=time.time(),
            )
        )
        batch.rows = []
        count += 1
    return count
