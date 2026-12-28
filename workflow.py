import os
import statistics
import time
from contextlib import contextmanager
from typing import TypedDict

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import update

from db import Batch, Record, Session, url
from detector import trend
from operations import estimate, queue_alert, reserve
from probes import digest
from providers import execute
from reliability import (
    BASE_BLOCKS,
    BLOCK_SIZE,
    LOOKS,
    MIN_BLOCKS,
    SENSITIVE_BLOCKS,
    SENSITIVE_POLICY,
    VERSION,
    Policy,
    classify,
    compare,
    desired_blocks,
    observations,
    quality,
)


class State(TypedDict, total=False):
    run: str
    status: str
    targets: list[str]
    budget: bool
    incident: str


def enqueue(s, endpoint, suite, base=None):
    cfg = endpoint.data.copy()
    cfg["adaptive_sampling"] = os.getenv("BL_ADAPTIVE_SAMPLING", "0") == "1"
    if os.getenv("BL_SENSITIVE_PROFILE", "0") == "1":
        cfg["sensitive_profile"] = True
    else:
        cfg.pop("sensitive_profile", None)
    cfg["step"] += 1
    endpoint.data = cfg
    fingerprint = digest(
        [
            suite.data["probes"],
            cfg["model"],
            cfg["provider"],
            cfg.get("url"),
            os.getenv("BL_ENCODER", "lexical"),
            "extract-v2",
            VERSION,
            cfg["adaptive_sampling"],
        ]
    )
    if cfg.get("campaign"):
        fingerprint = digest([fingerprint, cfg.get("route"), cfg.get("model_digest")])
    if cfg.get("sensitive_profile"):
        fingerprint = digest([fingerprint, "sensitive-v2"])
    look = None
    if base:
        reference = s.get(Record, base)
        s.refresh(reference, with_for_update=True)
        look = reference.data.get("looks_used", 0) + 1
        save(reference, looks_used=look)
    r = Record(
        project=endpoint.project,
        kind="run",
        data=dict(
            endpoint=endpoint.id,
            suite=suite.id,
            config=cfg,
            hash=fingerprint,
            base=base,
            look=look,
            detection_version=VERSION,
            status="QUEUED",
            trace=[],
            done=False,
        ),
        lease=0,
    )
    s.add(r)
    s.flush()
    return r.id


def save(r, **values):
    r.data = {**r.data, **values}


def summarize(rows):
    good = [x for x in rows if "error" not in x]
    return dict(
        count=len(rows),
        errors=len(rows) - len(good),
        tokens=sum(x["tokens"] for x in good),
        cost=sum(x["cost"] for x in good),
        latency=round(statistics.mean(x["latency"] for x in good), 1) if good else None,
        families={
            c: statistics.mean(x["passed"] for x in good if x["category"] == c)
            for c in sorted({x["category"] for x in good})
        },
        score=statistics.mean(x["passed"] for x in good) if good else None,
    )


def plan_for(s, r, sizes):
    probes = s.get(Record, r.data["suite"]).data["probes"]
    return [
        {**probe, "block": block}
        for block in range(max(sizes.values(), default=0))
        for _ in range(BLOCK_SIZE)
        for probe in probes
        if block < sizes.get(probe["category"], 0)
    ]


def sampling_plan(s, r, base):
    probes = s.get(Record, r.data["suite"]).data["probes"]
    sizes: dict[str, int] = {}
    starting = (
        SENSITIVE_BLOCKS if r.data["config"].get("sensitive_profile") else BASE_BLOCKS
    )
    for probe in probes:
        category = probe["category"]
        requested = (probe["repetitions"] + BLOCK_SIZE - 1) // BLOCK_SIZE
        sizes[category] = max(sizes.get(category, starting), requested)
    if base and r.data["config"].get("adaptive_sampling", False):
        reference = s.get(Batch, (base.id, "initial"))
        for category, count in desired_blocks(observations(reference.rows)).items():
            sizes[category] = max(sizes[category], count)
    while sizes and not fits(
        r.data["config"], plan_for(s, r, sizes) * (1 if base else 2)
    ):
        largest = max(sizes, key=lambda category: (sizes[category], category))
        if sizes[largest] <= MIN_BLOCKS:
            return {}
        sizes[largest] -= 1
    return sizes


def fits(cfg, plan):
    return len(plan) <= cfg["limit"] and estimate(cfg, plan) <= cfg["budget"] * 1e6


def collect(s, r, phase, plan):
    prior = s.get(Batch, (r.id, phase))
    if prior and prior.rows:
        return prior.rows
    cfg = r.data["config"]
    if prior and not cfg.get("campaign"):
        raise RuntimeError("ambiguous provider dispatch")
    if not plan:
        return []
    if prior:
        batch = prior
    else:
        if not reserve(s, r.project, len(plan), estimate(cfg, plan)):
            save(r, insufficient_reason="Daily project quota exhausted")
            return []
        batch = Batch(run=r.id, phase=phase, rows=[], reserved=len(plan))
        s.add(batch)
        s.commit()
    secret = s.get(Record, r.data["endpoint"]).secret
    s.commit()

    def heartbeat():
        r.lease = time.time() + 900
        s.commit()

    measured = execute(cfg, secret, plan, r.id + phase, heartbeat)
    if len(measured) != len(plan):
        raise RuntimeError("Incomplete provider dispatch response")
    batch.rows = [
        {**row, "block": probe["block"], "category": probe["category"]}
        for row, probe in zip(measured, plan, strict=True)
    ]
    s.commit()
    return batch.rows


@contextmanager
def transaction():
    with Session() as s:
        yield s
        s.commit()


def node(name):
    def call(state: State):
        with transaction() as s:
            r = s.get(Record, state["run"])
            if name not in r.data["trace"]:
                save(r, trace=r.data["trace"] + [name])
            d = r.data
            policy = (
                SENSITIVE_POLICY if d["config"].get("sensitive_profile") else Policy()
            )
            base = s.get(Record, d["base"]) if d["base"] else None
            if name == "monitor":
                if base and d["hash"] != base.data["hash"]:
                    return {"status": "CONFIG_CHANGED"}
                if base and (d.get("look") is None or d["look"] > LOOKS):
                    save(
                        r,
                        insufficient_reason="Sequential monitoring allowance exhausted",
                    )
                    return {"status": "INCONCLUSIVE"}
                sizes = d.get("sampling") or sampling_plan(s, r, base)
                save(r, sampling=sizes)
                plan = plan_for(s, r, sizes)
                rows = collect(s, r, "initial", plan)
                if not base and quality(rows) == "HEALTHY":
                    rows_b = collect(s, r, "reference-confirmation", plan)
                    save(r, extra=summarize(rows_b))
                    if quality(rows_b) != "HEALTHY":
                        return {"status": quality(rows_b)}
                save(r, **summarize(rows))
                return {"status": quality(rows)}
            if name == "compare":
                rows = s.get(Batch, (r.id, "initial")).rows
                if not base:
                    status = (
                        "HEALTHY"
                        if all(
                            len(blocks) >= MIN_BLOCKS
                            for batch_rows in (
                                rows,
                                s.get(Batch, (r.id, "reference-confirmation")).rows,
                            )
                            for blocks in observations(batch_rows).values()
                        )
                        else "INCONCLUSIVE"
                    )
                    return {"status": status}
                result = compare(
                    s.get(Batch, (base.id, "initial")).rows, rows, policy=policy
                )
                history = [
                    x.data["score"]
                    for x in s.query(Record)
                    .filter_by(project=r.project, kind="run")
                    .order_by(Record.created.desc())
                    .limit(60)
                    if x.data.get("hash") == d["hash"]
                    and x.data.get("endpoint") == d["endpoint"]
                    and x.data.get("base") == d["base"]
                    and x.data.get("score") is not None
                ]
                save(r, evidence=result, trend=trend(history[:6][::-1]))
                return {"status": result["status"]}
            if name == "candidate":
                save(r, status="CANDIDATE", candidate_at=time.time())
            if name == "quality":
                if d["errors"] > d["count"] * 0.1:
                    return {"status": "INCONCLUSIVE"}
            if name == "budget":
                return {"budget": d["count"] < d["config"]["limit"]}
            if name == "select":
                chosen: dict[str, int] = {}
                initial = plan_for(s, r, d["sampling"])
                for signal in sorted(d["evidence"]["signals"], key=lambda t: t["q"]):
                    category = signal["category"]
                    if category in chosen:
                        continue
                    for size in range(d["sampling"][category], MIN_BLOCKS - 1, -1):
                        if fits(
                            d["config"],
                            initial + plan_for(s, r, {**chosen, category: size}),
                        ):
                            chosen[category] = size
                            break
                save(r, targets=list(chosen), confirmation_sampling=chosen)
                return {"targets": list(chosen)}
            if name == "confirm":
                assert base is not None
                rows = collect(
                    s, r, "confirmation", plan_for(s, r, d["confirmation_sampling"])
                )
                ref = [
                    x
                    for x in s.get(Batch, (base.id, "reference-confirmation")).rows
                    if x["category"] in state["targets"]
                ]
                save(
                    r,
                    confirmation=compare(ref, rows, confirmation=True, policy=policy),
                    extra=summarize(rows),
                )
            if name == "classify":
                status = classify(d["evidence"], d["confirmation"])
                if status == "CONFIRMED":
                    affected = {
                        x["category"]
                        for x in d["confirmation"]["signals"]
                        if x["metric"] == "behavior"
                    }
                    recent = (
                        s.query(Record)
                        .filter_by(project=r.project, kind="run")
                        .order_by(Record.created.desc())
                        .limit(80)
                    )
                    patterns = []
                    for family in sorted(affected):
                        previous = [
                            record.data["families"][family]
                            for record in recent
                            if record.id != r.id
                            and record.data.get("base") == d["base"]
                            and record.data.get("done")
                            and family in record.data.get("families", {})
                        ]
                        patterns.append(
                            trend([*previous[:5][::-1], d["families"][family]])
                        )
                    pattern = (
                        "gradual"
                        if "gradual" in patterns
                        else "abrupt"
                        if "sudden" in patterns
                        else "undetermined"
                    )
                    save(r, drift_type=pattern)
                return {"status": status}
            if name == "insufficient":
                return {"status": "INCONCLUSIVE"}
            if name == "incident":
                iid = "incident-" + r.id
                if not s.get(Record, iid):
                    s.add(
                        Record(
                            id=iid,
                            project=r.project,
                            kind="incident",
                            data={
                                "run": r.id,
                                "state": "Open",
                                "endpoint": d["endpoint"],
                            },
                        )
                    )
                return {"incident": iid}
            if name == "report":
                status = state["status"]
                details = sorted(
                    {
                        t["category"] + " / " + t["metric"]
                        for t in d.get("evidence", {}).get("signals", [])
                    }
                )
                save(
                    r,
                    status=status,
                    report=f"{status} · {d['config']['model']} · "
                    + (", ".join(details) or "No confirmed behavioral signals"),
                    finished=time.time(),
                )
            if name == "notify" and state.get("incident") and not d.get("delivery"):
                if not d["config"].get("campaign"):
                    queue_alert(s, r)
                save(
                    r,
                    delivery="Queued"
                    if s.get(Record, "alert-" + r.id)
                    else "Dashboard",
                )
            return {}

    return call


def build(saver):
    g = StateGraph(State)
    for name in [
        "monitor",
        "compare",
        "candidate",
        "quality",
        "budget",
        "select",
        "confirm",
        "classify",
        "insufficient",
        "incident",
        "report",
        "notify",
    ]:
        g.add_node(name, node(name))
    for a, b in [
        (START, "monitor"),
        ("candidate", "quality"),
        ("confirm", "classify"),
        ("incident", "report"),
        ("insufficient", "report"),
        ("report", "notify"),
        ("notify", END),
    ]:
        g.add_edge(a, b)
    g.add_conditional_edges(
        "monitor", lambda x: "compare" if x["status"] == "HEALTHY" else "report"
    )
    g.add_conditional_edges(
        "compare", lambda x: "candidate" if x["status"] == "CANDIDATE" else "report"
    )
    g.add_conditional_edges(
        "quality", lambda x: "budget" if x["status"] == "CANDIDATE" else "report"
    )
    g.add_conditional_edges(
        "budget", lambda x: "select" if x["budget"] else "insufficient"
    )
    g.add_conditional_edges(
        "select", lambda x: "confirm" if x["targets"] else "insufficient"
    )
    g.add_conditional_edges(
        "classify", lambda x: "incident" if x["status"] == "CONFIRMED" else "report"
    )
    return g.compile(checkpointer=saver)


def investigate(rid):
    with transaction() as s:
        claimed = s.execute(
            update(Record)
            .where(Record.id == rid, Record.kind == "run", Record.lease < time.time())
            .values(lease=time.time() + 900)
        )
        if not claimed.rowcount:
            return
        run = s.get(Record, rid)
        if run.data["done"]:
            return
        save(
            run,
            status="RUNNING",
            attempts=run.data.get("attempts", 0) + 1,
            started_at=run.data.get("started_at", time.time()),
        )
    try:
        pg = url.startswith("postgres")
        ctx = (
            PostgresSaver.from_conn_string(url.replace("+psycopg", ""))
            if pg
            else SqliteSaver.from_conn_string(os.getenv("BL_CHECKPOINT", "graph.db"))
        )
        with ctx as saver:
            if pg:
                saver.setup()
            graph = build(saver)
            config = {"configurable": {"thread_id": rid}}
            snapshot = graph.get_state(config)
            if not snapshot.values or snapshot.next:
                graph.invoke(
                    None if snapshot.values else {"run": rid}, config, durability="sync"
                )
        with transaction() as s:
            run = s.get(Record, rid)
            run.lease = None
            save(run, done=True, status=run.data["report"].split(" · ")[0])
    except CollectionPaused:
        with transaction() as s:
            run = s.get(Record, rid)
            run.lease = time.time() - 1
            save(run, status="PAUSED", attempts=max(0, run.data["attempts"] - 1))
    except Exception as exc:
        with transaction() as s:
            run = s.get(Record, rid)
            last = run.data["attempts"] >= 3
            run.lease = None if last else time.time() + 15
            save(
                run,
                status="INCONCLUSIVE" if last else "RETRY",
                done=last,
                error=type(exc).__name__,
            )
        raise RuntimeError(type(exc).__name__) from None
