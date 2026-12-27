"""Exercise real PostgreSQL tenant policies, rollback, and archive visibility."""

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from archival import archive_due, read_rows
from db import ArchivedBatch, Batch, Record, Session, tenant_session


def run() -> None:
    if Session.kw["bind"].dialect.name != "postgresql":
        raise RuntimeError("This smoke check requires PostgreSQL")
    left, right = (uuid4().hex for _ in range(2))
    with Session.begin() as session:
        for project in (left, right):
            session.add(
                Record(
                    id=project,
                    project=project,
                    kind="run",
                    created=1,
                    data={
                        "base": "test-reference",
                        "done": True,
                        "status": "CONFIRMED",
                    },
                )
            )
        session.flush()
        for project in (left, right):
            session.add(
                Batch(
                    run=project, phase="initial", rows=[{"owner": project}], reserved=1
                )
            )
        session.flush()
        archive_due(session, 365 * 86400.0)
    for owner, outsider in ((left, right), (right, left)):
        with tenant_session(owner) as session:
            assert set(session.scalars(select(Record.id))) == {owner}
            assert set(session.scalars(select(Batch.run))) == {owner}
            assert set(session.scalars(select(ArchivedBatch.run))) == {owner}
            batch = session.get(Batch, (owner, "initial"))
            assert batch is not None and read_rows(session, batch) == [{"owner": owner}]
            assert session.get(Record, outsider) is None
            assert session.get(Batch, (outsider, "initial")) is None
        try:
            with tenant_session(owner) as session:
                session.add(Record(project=outsider, kind="audit", data={}))
                session.flush()
        except DBAPIError as error:
            assert getattr(error.orig, "sqlstate", None) == "42501"
        else:
            raise AssertionError("RLS accepted cross-project write")
    print(
        "PostgreSQL RLS denied cross-tenant reads and writes and scoped archived evidence",
        flush=True,
    )


if __name__ == "__main__":
    run()
