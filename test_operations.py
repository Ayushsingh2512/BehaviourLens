import json
from concurrent.futures import ThreadPoolExecutor

import httpx
from cryptography.fernet import Fernet
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import operations
from db import Base, Quota, Record


def test_atomic_quota(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "quota.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    monkeypatch.setenv("BL_DAILY_CALLS", "70")
    monkeypatch.setenv("BL_DAILY_MICROUSD", "100")

    def attempt(_):
        with factory.begin() as session:
            return operations.reserve(session, "tenant", 10, 20)

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert sum(pool.map(attempt, range(18))) == 5
    with factory.begin() as session:
        assert session.query(Quota).one().micros == 100
        assert operations.reserve(session, "other", 10, 20)
        assert not operations.reserve(session, "other", 71, 1)


def test_signed_delivery_retries(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "alerts.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    monkeypatch.setattr(operations, "Session", factory)
    monkeypatch.setenv("BL_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(
        operations, "allowed", lambda *a, **kw: ("https://example.org", "example.org")
    )
    key = "k" * 32
    settings = (
        operations.cipher()
        .encrypt(json.dumps({"key": key, "url": "https://example.org"}).encode())
        .decode()
    )
    sent = []

    def reply(request):
        timestamp = int(request.headers["X-BehaviourLens-Timestamp"])
        signature = request.headers["X-BehaviourLens-Signature"]
        identifier = request.headers["Idempotency-Key"]
        assert operations.verify_signature(
            key, timestamp, identifier, request.content, signature, now=timestamp
        )
        assert not operations.verify_signature(
            key, timestamp, identifier, request.content + b"!", signature, now=timestamp
        )
        assert not operations.verify_signature(
            key, timestamp, identifier, request.content, signature, now=timestamp + 301
        )
        sent.append(identifier)
        return httpx.Response(500 if len(sent) == 1 else 204)

    client = httpx.Client
    monkeypatch.setattr(
        operations.httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(reply)),
    )
    with factory.begin() as session:
        run = Record(id="r", project="tenant", kind="run", data={"report": "CONFIRMED"})
        session.add_all(
            [
                run,
                Record(
                    project="tenant",
                    kind="hook",
                    data={"signing": True},
                    secret=settings,
                ),
            ]
        )
        session.flush()
        operations.queue_alert(session, run)
        session.flush()
        operations.queue_alert(session, run)
    operations.deliver("alert-r")
    operations.deliver("alert-r")
    with factory.begin() as session:
        assert len(sent) == 1
        assert session.get(Record, "r").data["delivery"] == "Retry scheduled"
        session.get(Record, "alert-r").due = 0
    operations.deliver("alert-r")
    with factory.begin() as session:
        assert session.get(Record, "r").data["delivery"] == "Delivered"
        assert session.get(Record, "alert-r").secret is None
    assert sent == ["alert-r", "alert-r"]
