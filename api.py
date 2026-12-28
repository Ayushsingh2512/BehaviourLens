import asyncio
import hmac
import json
import logging
import os
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager

import redis
import yaml
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import Counter as Metric
from prometheus_client import generate_latest
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, or_, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError

from archival import read_rows
from benchmark import evaluate
from db import Batch, Quota, Record, engine, tenant_session
from jobs import broker, tick
from live_eval.report import summarize as summarize_live
from probes import MODES, Probe, digest, standard
from providers import URLS, allowed, cipher
from workflow import enqueue, save

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    if not os.getenv("BL_TOKEN") or len(os.environ["BL_TOKEN"]) < 20:
        raise RuntimeError("Run init_env.py first")
    cipher()

    async def poll():
        while True:
            try:
                await asyncio.to_thread(tick.run)
            except (SQLAlchemyError, redis.RedisError) as exc:
                log.warning(
                    "Offline scheduler dependency unavailable (%s)", type(exc).__name__
                )
            await asyncio.sleep(2)

    task = None if broker else asyncio.create_task(poll())
    yield
    if task:
        task.cancel()


app = FastAPI(title="BehaviourLens", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "BL_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
FastAPIInstrumentor.instrument_app(app, tracer_provider=TracerProvider())
requests = Metric("lens_api_requests", "Requests", ["method"])
rates: Counter[str] = Counter()
lock = threading.Lock()


@app.middleware("http")
async def limit(req: Request, call_next):
    length = req.headers.get("content-length", "0")
    if not length.isascii() or not length.isdecimal():
        return Response(status_code=400)
    length = length.lstrip("0") or "0"
    if len(length) > 6 or int(length) > 100000 or "transfer-encoding" in req.headers:
        return Response(status_code=413)
    with lock:
        bucket = int(time.time() / 60)
        if rates.get("bucket") != bucket:
            rates.clear()
            rates["bucket"] = bucket
        peer = req.client.host if req.client else "unknown"
        rates[peer] += 1
        if rates[peer] > 180:
            return Response(status_code=429)
    requests.labels(
        req.method if req.method in {"GET", "POST", "OPTIONS"} else "OTHER"
    ).inc()
    return await call_next(req)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse({"detail": "Invalid request fields"}, 422)


def auth(req: Request):
    scheme, _, token = req.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Invalid project token")
    keys = {
        os.environ["BL_TOKEN"]: ["default", "admin"],
        **json.loads(os.getenv("BL_ACCESS", "{}")),
    }
    for key, (project, role) in keys.items():
        if hmac.compare_digest(token.encode(), key.encode()):
            if req.method != "GET" and role != "admin":
                raise HTTPException(403)
            return project
    raise HTTPException(401, "Invalid project token")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("select id from records limit 1"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
    if broker:
        try:
            with redis.Redis.from_url(
                broker, socket_timeout=1, socket_connect_timeout=1
            ) as client:
                client.ping()
        except redis.RedisError:
            raise HTTPException(503, "Queue unavailable") from None
    return health()


@app.get("/metrics")
def metrics(req: Request, project=Depends(auth)):
    token = req.headers["authorization"].partition(" ")[2]
    if not hmac.compare_digest(token.encode(), os.environ["BL_TOKEN"].encode()):
        raise HTTPException(403, "Operator token required")
    return Response(generate_latest(), media_type="text/plain")


def item(s, project, kind, id):
    x = s.query(Record).filter_by(project=project, id=id, kind=kind).first()
    if not x:
        raise HTTPException(404, "Resource unavailable")
    return x


def public(x):
    return {**x.data, "id": x.id, "created": x.created, "due": x.due}


@app.get("/state")
def state(project=Depends(auth)):
    default = "core-" + digest(project)[:24]
    with tenant_session(project) as s:
        initialized = s.get(Record, default) is not None
    if not initialized:
        with tenant_session(project, write=True) as s:
            suite = dict(
                project=project,
                kind="suite",
                id=default,
                data=dict(name="Core behaviors", version=1, probes=standard()),
            )
            if s.get_bind().dialect.name == "postgresql":
                s.execute(
                    pg_insert(Record)
                    .values(**suite)
                    .on_conflict_do_nothing(index_elements=[Record.id])
                )
            elif not s.get(Record, default):
                s.add(Record(**suite))
    with tenant_session(project) as s:
        result = {
            "project": project,
            "providers": [
                dict(
                    name=k,
                    credentials=k not in ("Simulator", "Ollama"),
                    protocol=k
                    if k in ("Gemini", "Claude", "Ollama", "Cloudflare", "Simulator")
                    else "OpenAI",
                )
                for k in URLS
            ],
            "modes": MODES,
        }
        for kind in [
            "endpoint",
            "suite",
            "incident",
            "run",
            "hook",
            "audit",
            "benchmark",
        ]:
            records = (
                s.query(Record)
                .filter_by(project=project, kind=kind)
                .order_by(Record.created.desc())
            )
            if kind in ("run", "audit", "benchmark", "incident"):
                records = records.limit(100)
            result[kind] = [public(x) for x in records]
            if kind == "run":
                for r in result[kind]:
                    for field in ["confirmation", "evidence"]:
                        if field in r:
                            r[field].pop("tests", None)
        campaigns = (
            s.query(Record)
            .filter_by(project=project, kind="live_campaign")
            .order_by(Record.created.desc())
            .limit(50)
        )
        result["live_campaigns"] = [
            {
                **{
                    name: campaign.data.get(name)
                    for name in (
                        "provider",
                        "model",
                        "route",
                        "profile",
                        "split",
                        "state",
                        "catalog_verified",
                        "baseline_required_calls",
                        "detail",
                        "quota",
                    )
                },
                "id": campaign.id,
                "metrics": summarize_live(campaign.data.get("results", [])),
                "baseline": campaign.data.get("baseline"),
                "latest_run": next(
                    (
                        r["id"]
                        for r in reversed(campaign.data.get("results", []))
                        if r["kind"] == "monitor"
                    ),
                    None,
                ),
                "latest_latency": next(
                    (
                        r["inference_latency_ms"]
                        for r in reversed(campaign.data.get("results", []))
                        if r.get("inference_latency_ms", {}).get("n")
                    ),
                    None,
                ),
            }
            for campaign in campaigns
        ]
        return result


@app.get("/diagnostics")
def diagnostics(project=Depends(auth)):
    now = time.time()
    with tenant_session(project) as session:
        ledger = session.get(Quota, (project, int(now // 86400)))
        runs = session.query(Record).filter_by(project=project, kind="run")
        alerts = session.query(Record).filter_by(project=project, kind="alert")
        return {
            "waiting_runs": runs.filter(Record.lease <= now).count(),
            "leased_runs": runs.filter(Record.lease > now).count(),
            "pending_alerts": alerts.filter(Record.due.is_not(None)).count(),
            "daily_reserved_calls": ledger.calls if ledger else 0,
            "daily_reserved_microusd": ledger.micros if ledger else 0,
        }


@app.get("/history/{kind}")
def history(
    kind: str,
    limit: int = Query(50, ge=1, le=100),
    before: str | None = None,
    project=Depends(auth),
):
    if kind not in {"run", "incident", "audit", "benchmark"}:
        raise HTTPException(404)
    with tenant_session(project) as session:
        query = session.query(Record).filter_by(project=project, kind=kind)
        if before:
            cursor = item(session, project, kind, before)
            query = query.filter(
                or_(
                    Record.created < cursor.created,
                    and_(Record.created == cursor.created, Record.id < cursor.id),
                )
            )
        rows = (
            query.order_by(Record.created.desc(), Record.id.desc())
            .limit(limit + 1)
            .all()
        )
        entries = [public(record) for record in rows[:limit]]
        if kind == "run":
            for entry in entries:
                for field in ("evidence", "confirmation"):
                    if field in entry:
                        entry[field] = {
                            k: v for k, v in entry[field].items() if k != "tests"
                        }
        return {
            "items": entries,
            "next": entries[-1]["id"] if len(rows) > limit else None,
        }


@app.get("/runs/{rid}")
def evidence(rid: str, project=Depends(auth)):
    with tenant_session(project) as s:
        run = item(s, project, "run", rid)
        return {
            **public(run),
            "observations": {
                b.phase: read_rows(s, b) for b in s.query(Batch).filter_by(run=rid)
            },
        }


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    name: str = Field(default="Offline lab", min_length=1, max_length=60)
    model: str = Field(default="sim-1", pattern=r"^[A-Za-z0-9_.:/-]{1,100}$")
    provider: str = "Simulator"
    url: str = Field(default="", max_length=300)
    key: str = Field(default="", max_length=4000)
    limit: int = Field(default=1200, ge=1, le=5000)
    budget: float = Field(default=1, ge=0, le=100)
    price: float = Field(default=0, ge=0, le=10000)
    endpoint: str = ""
    suite: str = ""
    base: str = ""
    mode: str = "stable"
    interval: int = Field(default=0, ge=0, le=43200)
    content: str = Field(default="", max_length=64000)
    id: str = ""


@app.post("/actions/{op}")
def action(op: str, a: Action, project=Depends(auth)):
    def require(ok, why="Invalid configuration"):
        if not ok:
            raise HTTPException(422, why)

    with tenant_session(project, write=True) as s:

        def add(kind, data, secret=""):
            x = Record(
                kind=kind,
                data=data,
                project=project,
                secret=cipher().encrypt(secret.encode()).decode() if secret else None,
            )
            s.add(x)
            s.flush()
            return x

        result = {}
        if op == "register":
            require(a.provider in URLS)
            require(
                a.provider in ("Simulator", "Ollama") or (a.price > 0 and a.key),
                "Set a key and conservative USD per million tokens",
            )
            if a.provider == "Compatible":
                try:
                    allowed(a.url)
                except Exception:
                    raise HTTPException(
                        422, "Endpoint must be approved HTTPS"
                    ) from None
            cfg = a.model_dump(
                include={"name", "model", "provider", "price", "limit", "budget"}
            )
            cfg.update(
                url=a.url if a.provider == "Compatible" else "",
                mode="stable",
                step=0,
                interval=0,
            )
            result = {"id": add("endpoint", cfg, a.key).id}
        elif op == "suite":
            try:
                if any(
                    isinstance(t, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken))
                    for t in yaml.scan(a.content)
                ):
                    raise ValueError()
                data = yaml.safe_load(a.content)
                if isinstance(data, dict):
                    data = [data]
                if not 1 <= len(data) <= 60:
                    raise ValueError()
                probes = [Probe.model_validate(p).model_dump() for p in data]
                for p in probes:
                    if p["evaluator"] == "json":
                        json.loads(p["expected"])
                if len({p["id"] for p in probes}) != len(probes):
                    raise ValueError()
            except Exception:
                raise HTTPException(
                    422, "Check YAML or JSON probe fields and unique IDs"
                ) from None
            version = 1 + sum(
                x.data["name"] == a.name
                for x in s.query(Record).filter_by(kind="suite", project=project)
            )
            result = {
                "id": add("suite", dict(name=a.name, version=version, probes=probes)).id
            }
        elif op in ("schedule", "baseline", "monitor", "simulate"):
            e = item(s, project, "endpoint", a.endpoint)
            s.refresh(e, with_for_update=True)
            require(
                not e.data.get("campaign"), "Use the campaign runner for this endpoint"
            )
            if op == "simulate":
                require(e.data["provider"] == "Simulator" and a.mode in MODES)
                save(e, mode=a.mode, step=0)
            elif op == "schedule" and not a.interval:
                save(e, interval=0)
                e.due = None
            else:
                suite = item(s, project, "suite", a.suite)
                if op != "baseline":
                    b = item(s, project, "run", a.base)
                    require(
                        b.data["done"]
                        and b.data["status"] == "HEALTHY"
                        and not b.data["base"]
                        and b.data["endpoint"] == e.id,
                        "Select a healthy baseline for this model",
                    )
                if op == "schedule":
                    save(e, interval=a.interval, suite=suite.id, base=a.base)
                    e.due = time.time() + a.interval * 60
                else:
                    result = {
                        "id": enqueue(s, e, suite, a.base if op == "monitor" else None)
                    }
        elif op == "resolve":
            save(
                item(s, project, "incident", a.id),
                state="Resolved",
                resolved=time.time(),
            )
        elif op == "hook":
            if a.url:
                require(len(a.key) >= 32, "Use a signing key of at least 32 characters")
                try:
                    allowed(a.url)
                except Exception:
                    raise HTTPException(422, "Webhook must be approved HTTPS") from None
            s.query(Record).filter_by(kind="hook", project=project).delete()
            add(
                "hook",
                {"enabled": bool(a.url), "signing": bool(a.url)},
                json.dumps({"url": a.url, "key": a.key}) if a.url else "",
            )
        elif op == "benchmark":
            add("benchmark", evaluate())
        else:
            raise HTTPException(404)
        add("audit", {"action": op, "resource": result.get("id") or a.endpoint or a.id})
        return result
