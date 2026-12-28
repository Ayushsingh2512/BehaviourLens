"""Audit first-read concurrency and tenant filtering on a disposable PostgreSQL database."""

import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from api import app
from db import Record, Session, engine, tenant_session
from smoke_rls import run as rls_smoke


def run():
    assert engine.dialect.name == "postgresql", "Use a disposable PostgreSQL database"
    rls_smoke()
    tenant, foreign = uuid4().hex, uuid4().hex
    local_token, foreign_token = secrets.token_hex(24), secrets.token_hex(24)
    os.environ["BL_TOKEN"] = secrets.token_hex(24)
    os.environ["BL_ACCESS"] = json.dumps(
        {local_token: [tenant, "admin"], foreign_token: [foreign, "admin"]}
    )

    def state():
        response = TestClient(app).get(
            "/state", headers={"Authorization": f"Bearer {local_token}"}
        )
        response.raise_for_status()
        return response.json()["suite"][0]["id"]

    with ThreadPoolExecutor(max_workers=6) as workers:
        suites = list(workers.map(lambda _: state(), range(12)))
    assert len(set(suites)) == 1
    with Session.begin() as session:
        assert (
            session.query(Record).filter_by(project=tenant, kind="suite").count() == 1
        )
        version = session.execute(text("SHOW server_version")).scalar_one()
        revision = session.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    with tenant_session(foreign) as session:
        assert session.get(Record, suites[0]) is None
    response = TestClient(app).get(
        "/state", headers={"Authorization": f"Bearer {foreign_token}"}
    )
    response.raise_for_status()
    assert response.json()["suite"][0]["id"] != suites[0]
    print(
        json.dumps(
            {
                "server_version": version,
                "migration_revision": revision,
                "first_read_requests": len(suites),
                "created_suites": 1,
                "api_isolation": True,
            }
        )
    )


if __name__ == "__main__":
    run()
