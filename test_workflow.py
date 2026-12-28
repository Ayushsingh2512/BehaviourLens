import json
import os

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import workflow
from api import app
from db import Base, Session
from workflow import investigate


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    original = Session.kw["bind"]
    Session.configure(bind=engine)
    monkeypatch.setenv("BL_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("BL_TOKEN", "a" * 30)
    monkeypatch.setenv("BL_CHECKPOINT", str(tmp_path / "graph.db"))
    monkeypatch.setenv(
        "BL_ACCESS",
        json.dumps({"other": ["b", "admin"], "view": ["default", "viewer"]}),
    )
    monkeypatch.setattr(workflow, "url", "sqlite://")
    c = TestClient(app, headers={"Authorization": "Bearer " + os.environ["BL_TOKEN"]})
    yield c
    Session.configure(bind=original)


def test_full(client):
    def act(op, **kw):
        resp = client.post("/actions/" + op, json=kw)
        assert resp.status_code == 200, resp.text
        return resp.json().get("id")

    suite = client.get("/state").json()["suite"][0]["id"]
    endpoint = act("register")
    args = dict(endpoint=endpoint, suite=suite)
    base = act("baseline", **args)
    investigate(base)
    args["base"] = base
    act("schedule", interval=30, **args)
    act("simulate", endpoint=endpoint, mode="json")
    rid = act("monitor", **args)
    investigate(rid)
    investigate(rid)
    data = client.get("/runs/" + rid).json()
    assert data["status"] == "CONFIRMED"
    assert data["trace"].index("candidate") < data["trace"].index("confirm")
    assert data["extra"]["count"] < data["count"]
    assert len(client.get("/state").json()["incident"]) == 1
    assert (
        client.get(
            "/runs/" + rid, headers={"Authorization": "Bearer other"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/actions/register", json={}, headers={"Authorization": "Bearer view"}
        ).status_code
        == 403
    )
    assert (
        client.get("/state", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )
    act("simulate", endpoint=endpoint, mode="recovery")
    rid = act("monitor", **args)
    investigate(rid)
    assert client.get("/runs/" + rid).json()["status"] == "HEALTHY"
    diag = client.get("/diagnostics").json()
    assert diag["daily_reserved_calls"] > 1200 and diag["waiting_runs"] == 0
    assert (
        client.get("/diagnostics", headers={"Authorization": "Bearer other"}).json()[
            "daily_reserved_calls"
        ]
        == 0
    )
    first = client.get("/history/run?limit=1").json()
    later = client.get("/history/run", params={"before": first["next"]}).json()
    assert first["items"][0]["id"] == rid and rid not in {
        r["id"] for r in later["items"]
    }
    assert (
        client.get(
            "/history/run",
            params={"before": rid},
            headers={"Authorization": "Bearer other"},
        ).status_code
        == 404
    )


def test_limits(client):
    assert (
        client.post(
            "/actions/register",
            json={
                "provider": "Compatible",
                "url": "https://127.0.0.1",
                "key": "secret",
                "price": 2,
            },
        ).status_code
        == 422
    )
    assert (
        client.post("/actions/suite", json={"content": "a: &foo [*foo]"}).status_code
        == 422
    )
    assert (
        "secret"
        not in client.post("/actions/register", json={"limit": 0, "key": "secret"}).text
    )


def test_resume_and_budget(client, monkeypatch):
    suite = client.get("/state").json()["suite"][0]["id"]
    endpoint = client.post("/actions/register", json={"limit": 1200}).json()["id"]
    args = dict(suite=suite, endpoint=endpoint)
    base = client.post("/actions/baseline", json=args).json()["id"]
    investigate(base)
    with Session.begin() as session:
        model = session.get(workflow.Record, endpoint)
        workflow.save(model, limit=560)
    client.post("/actions/simulate", json={"mode": "json", "endpoint": endpoint})
    rid = client.post("/actions/monitor", json={**args, "base": base}).json()["id"]
    with monkeypatch.context() as mp:

        def interrupt(*args, **kwargs):
            raise InterruptedError()

        mp.setattr(workflow, "compare", interrupt)
        with pytest.raises(RuntimeError):
            investigate(rid)
    with Session.begin() as s:
        s.get(workflow.Record, rid).lease = 0

    def forbidden(*args):
        pytest.fail(
            "A saved observation batch must never be replayed against a provider"
        )

    monkeypatch.setattr(workflow, "execute", forbidden)
    investigate(rid)
    r = client.get("/runs/" + rid).json()
    assert r["status"] == "INCONCLUSIVE" and "insufficient" in r["trace"]
    assert (
        len(r["observations"]["initial"]) == 560
        and not client.get("/state").json()["incident"]
    )


def test_configuration_and_incident_actions(client, monkeypatch):
    def post(action, **values):
        return client.post("/actions/" + action, json=values)

    custom = """- id: check-four
  category: Reasoning
  prompt: Return four
  expected: "4"
  evaluator: exact
"""
    assert post("suite", name="Math", content=custom).status_code == 200
    assert post("suite", name="Math", content=custom).status_code == 200
    assert post("suite", content=custom + "\n" + custom).status_code == 422
    suites = client.get("/state").json()["suite"]
    assert {s["version"] for s in suites if s["name"] == "Math"} == {1, 2}
    assert post("register", provider="Claude").status_code == 422
    assert (
        post("register", provider="Claude", key="provider-key", price=10).status_code
        == 200
    )
    assert "provider-key" not in client.get("/state").text
    monkeypatch.setattr("api.allowed", lambda url: url)
    assert post("hook", url="https://receiver.example").status_code == 422
    assert (
        post("hook", url="https://receiver.example", key="hook-key" * 5).status_code
        == 200
    )
    assert "receiver.example" not in client.get("/state").text
    assert post("hook", url="").status_code == 200
    assert not client.get("/state").json()["hook"][0]["enabled"]
    assert post("resolve", id="missing").status_code == 404
    assert post("missing-action").status_code == 404


def test_readiness_separates_dependency_failures(client, monkeypatch):
    import redis
    from sqlalchemy.exc import OperationalError

    def database_unavailable(*args):
        raise OperationalError("readiness", None, OSError("offline"))

    with monkeypatch.context() as scoped:
        scoped.setattr("api.engine.connect", database_unavailable)
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 200
    with monkeypatch.context() as scoped:
        scoped.setattr("api.broker", "redis://example.invalid")

        def broker_unavailable(*args, **kwargs):
            raise redis.ConnectionError("offline")

        scoped.setattr(redis.Redis, "from_url", broker_unavailable)
        # The fixture rebinds the ORM, while readiness normally uses the configured engine.
        scoped.setattr("api.engine", Session.kw["bind"])
        reply = client.get("/ready")
        assert reply.status_code == 503
        assert reply.json()["detail"] == "Queue unavailable"


def test_live_dashboard_summarizes_only_its_project(client):
    from db import Record

    with Session.begin() as session:
        for project, model in (
            ("default", "own-test-model"),
            ("b", "foreign-test-model"),
        ):
            session.add(
                Record(
                    kind="live_campaign",
                    project=project,
                    data={
                        "provider": "Ollama",
                        "model": model,
                        "state": "underpowered",
                        "catalog_verified": True,
                        "results": [],
                        "attempt_history": [{"internal": "hidden"}],
                    },
                )
            )
    rows = client.get("/state").json()["live_campaigns"]
    assert [r["model"] for r in rows] == ["own-test-model"]
    assert rows[0]["state"] == "underpowered"
    assert rows[0]["metrics"]["n"] == 0
    assert "attempt_history" not in rows[0]
    other = client.get("/state", headers={"Authorization": "Bearer other"}).json()[
        "live_campaigns"
    ]
    assert [r["model"] for r in other] == ["foreign-test-model"]
