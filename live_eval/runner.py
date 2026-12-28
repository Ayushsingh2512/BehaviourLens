"""Persist experiment progress around the production graph, including incomplete attempts."""

import os
import sqlite3
import time
from contextlib import closing
from typing import Any

from sqlalchemy import select

from archival import read_rows
from db import Batch, Record, Session
from live_eval.catalog import Blocked
from live_eval.ledger import Ledger
from live_eval.report import latency_summary
from live_eval.transport import BEHAVIORAL, TARGETS, Dispatch, token_reserve
from probes import digest, standard
from providers import campaign_transport
from reliability import BASE_BLOCKS, BLOCK_SIZE, LOOKS, SENSITIVE_BLOCKS
from workflow import enqueue, investigate, save


def subset(categories: list[str], probes_per_family: int) -> list[dict]:
    normal = standard()
    return [
        probe
        for family in categories
        for probe in [p for p in normal if p["category"] == family][:probes_per_family]
    ]


def planned_baseline(probes: list[dict], profile: str) -> list[int]:
    blocks = SENSITIVE_BLOCKS if profile == "sensitivity" else BASE_BLOCKS
    return [token_reserve(p) for _ in range(2 * blocks * BLOCK_SIZE) for p in probes]


def planned_steps(recipe: list[dict]) -> list[dict]:
    return [dict(scenario="stable", magnitude=0.0, kind="baseline"), *recipe]


def run_record(id: str) -> dict[str, Any]:
    with Session() as session:
        run = session.get(Record, id)
        assert run is not None
        data = run.data.copy()
        panels = {}
        all_rows = []
        for batch in session.scalars(select(Batch).where(Batch.run == id)):
            rows = read_rows(session, batch)
            good = [r for r in rows if "error" not in r]
            all_rows.extend(rows)
            panels[batch.phase] = {
                "planned": batch.reserved,
                "observed": len(good),
                "blocked": sum(r.get("error") == "quota_paused" for r in rows),
            }
        return {
            **data,
            "id": id,
            "inference_latency_ms": latency_summary(
                [
                    {"latency": r["inference_latency"]}
                    for r in all_rows
                    if "inference_latency" in r
                ]
            ),
            "lease": run.lease,
            "panels": panels,
            "input_tokens": sum(r.get("input_tokens") or 0 for r in all_rows),
            "output_tokens": sum(r.get("output_tokens") or 0 for r in all_rows),
            "input_tokens_reported_rows": sum(
                r.get("input_tokens") is not None for r in all_rows
            ),
            "output_tokens_reported_rows": sum(
                r.get("output_tokens") is not None for r in all_rows
            ),
            "returned_models": sorted(
                {r["returned_model"] for r in all_rows if r.get("returned_model")}
            ),
            "returned_routes": sorted(
                {r["returned_route"] for r in all_rows if r.get("returned_route")}
            ),
            "reported_cost_usd": sum(
                float(r["reported_cost_usd"])
                for r in all_rows
                if r.get("reported_cost_usd") is not None
            )
            if any(r.get("reported_cost_usd") is not None for r in all_rows)
            else None,
        }


def record_result(info: dict, step: dict, ledger: Ledger) -> dict:
    config = info.get("config", {})
    profile = (
        "sensitivity"
        if config.get("sensitive_profile")
        else "adaptive"
        if config.get("adaptive_sampling")
        else "fixed"
    )
    with closing(ledger.connect()) as c:
        attempts = c.execute(
            "SELECT at,outcome,observed_tokens FROM attempts WHERE phase IN (?,?,?) ORDER BY id",
            tuple(
                info["id"] + p
                for p in ("initial", "reference-confirmation", "confirmation")
            ),
        ).fetchall()
    earliest = attempts[0][0] if attempts else None
    successful = sum(outcome == "200" for _, outcome, _ in attempts)
    return {
        "id": info["id"],
        "scenario": step["scenario"],
        "category": TARGETS.get(step["scenario"], "all"),
        "magnitude": step["magnitude"],
        "behavioral_positive": step["scenario"] in BEHAVIORAL and step["magnitude"] > 0,
        "kind": step.get("kind", "monitor"),
        "data_origin": "proxy_fault"
        if step["scenario"] in ("timeout", "outage", "rate_limit")
        else "controlled_proxy"
        if step["scenario"] in BEHAVIORAL | {"latency"}
        else "live",
        "profile": profile,
        "classification": info["status"],
        "attempts": len(attempts),
        "successful_inferences": successful,
        "blocking": sum(x["blocked"] for x in info["panels"].values()),
        "fingerprint": info["hash"],
        "detection_version": info["detection_version"],
        "elapsed_seconds": max(0, info["finished"] - earliest)
        if earliest and info.get("finished")
        else None,
        **{
            k: info.get(k)
            for k in (
                "panels",
                "input_tokens",
                "output_tokens",
                "input_tokens_reported_rows",
                "output_tokens_reported_rows",
                "returned_models",
                "returned_routes",
                "reported_cost_usd",
                "evidence",
                "confirmation",
                "inference_latency_ms",
            )
        },
    }


def campaign(
    entry: dict,
    qualification: dict,
    ledger: Ledger,
    *,
    profile: str,
    split: str,
    project: str,
    recipe: list[dict],
    categories: list[str],
    probes_per_family: int,
    interval: float,
    substitute: str | None = None,
) -> dict:
    probes = subset(categories, probes_per_family)
    sizes = planned_baseline(probes, profile)
    if not probes or len(sizes) > 5000 or not len(recipe) <= LOOKS:
        raise Blocked(
            "Campaign does not fit the graph's reference or sequential budget"
        )
    identity = [
        project,
        entry["provider"],
        entry["model"],
        entry.get("route"),
        qualification.get("digest"),
        profile,
        split,
        recipe,
        probes,
        substitute,
        "live-v1",
    ]
    ollama_settings = {
        key: entry[key] for key in ("ollama_think", "ollama_num_ctx") if key in entry
    }
    if ollama_settings:
        identity.append(ollama_settings)
    key = "live-" + digest(identity)[:32]
    with closing(
        sqlite3.connect(ledger.path + ".runner", timeout=0, isolation_level=None)
    ) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise Blocked("Another campaign is using this ledger") from None
        return advance(
            entry,
            qualification,
            ledger,
            key,
            project,
            profile,
            split,
            recipe,
            probes,
            sizes,
            interval,
            substitute,
        )


def advance(
    entry,
    qualification,
    ledger,
    key,
    project,
    profile,
    split,
    recipe,
    probes,
    sizes,
    interval,
    substitute,
):
    with Session.begin() as session:
        state = session.get(Record, key)
        if not state:
            state = Record(
                id=key,
                project=project,
                kind="live_campaign",
                data={
                    **qualification,
                    "profile": profile,
                    "split": split,
                    "state": "ready",
                    "results": [],
                    "attempt_history": [],
                    "index": 0,
                    "pending": None,
                    "baseline": None,
                    "baseline_required_calls": len(sizes),
                    "suite_hash": digest(probes),
                },
            )
            session.add_all(
                [
                    Record(
                        id=key + "-suite",
                        project=project,
                        kind="suite",
                        data={"name": "Live campaign " + profile, "probes": probes},
                    ),
                    Record(
                        id=key + "-endpoint",
                        project=project,
                        kind="endpoint",
                        data={
                            "name": f"{entry['provider']} · campaign",
                            "provider": entry["provider"],
                            "model": entry["model"],
                            "step": 0,
                            "mode": "stable",
                            "price": 0,
                            "limit": len(sizes),
                            "budget": 0,
                            "campaign": key,
                            "route": entry.get("route"),
                            "model_digest": qualification.get("digest"),
                            **{
                                k: entry[k]
                                for k in ("ollama_think", "ollama_num_ctx")
                                if k in entry
                            },
                        },
                    ),
                    state,
                ]
            )
        if (
            not state.data["baseline"]
            and not state.data["pending"]
            and not ledger.daily_room(entry["provider"], entry["limits"], sizes)
        ):
            save(
                state,
                state="underpowered",
                detail="Daily request/token budget cannot fit both reference panels",
            )
            return state.data
    steps = planned_steps(recipe)
    saved_profile = os.environ.get("BL_SENSITIVE_PROFILE")
    saved_adaptive = os.environ.get("BL_ADAPTIVE_SAMPLING")
    os.environ["BL_SENSITIVE_PROFILE"] = "1" if profile == "sensitivity" else "0"
    os.environ["BL_ADAPTIVE_SAMPLING"] = "1" if profile == "adaptive" else "0"
    try:
        while True:
            with Session.begin() as session:
                state = session.get(Record, key, with_for_update=True)
                assert state is not None
                current = state.data
                if current["index"] >= len(steps):
                    save(state, state="complete")
                    return state.data
                if current.get("next_at", 0) > time.time():
                    return current
                step = steps[current["index"]]
                run_id = current["pending"]
                if not run_id:
                    ep = session.get(Record, key + "-endpoint")
                    assert ep is not None
                    if bool(ep.data.get("url")) != (
                        step["scenario"] == "configuration"
                    ):
                        save(
                            ep,
                            url="intentional-client-change"
                            if step["scenario"] == "configuration"
                            else None,
                        )
                    run_id = enqueue(
                        session,
                        ep,
                        session.get(Record, key + "-suite"),
                        current["baseline"],
                    )
                    save(state, pending=run_id, state="running")
            dispatch = Dispatch(
                ledger, entry, step["scenario"], step["magnitude"], key, substitute
            )
            context = campaign_transport.set(dispatch)
            try:
                try:
                    investigate(run_id)
                except RuntimeError:
                    pass
            finally:
                campaign_transport.reset(context)
            info = run_record(run_id)
            with Session.begin() as session:
                state = session.get(Record, key, with_for_update=True)
                assert state is not None
                if not info["done"]:
                    save(
                        state,
                        state="pending_recovery",
                        next_at=max(time.time(), info["lease"] or 0),
                    )
                    return state.data
                result = record_result(info, step, ledger)
                if dispatch.paused or result["blocking"]:
                    summary = ledger.summary(entry["provider"])
                    save(
                        state,
                        state="paused",
                        pending=None,
                        next_at=max(time.time() + 60, summary["cooldown_until"] or 0),
                        attempt_history=[*state.data["attempt_history"], result],
                        quota=summary,
                    )
                    return state.data
                save(
                    state,
                    pending=None,
                    index=state.data["index"] + 1,
                    results=[*state.data["results"], result],
                    quota=ledger.summary(entry["provider"]),
                )
                if step.get("kind") == "baseline":
                    if info["status"] != "HEALTHY":
                        save(state, state="baseline_unusable", index=0)
                        return state.data
                    save(state, baseline=run_id)
                if interval and state.data["index"] < len(steps):
                    save(state, state="scheduled", next_at=time.time() + interval)
                    return state.data
    finally:
        for name, value in (
            ("BL_SENSITIVE_PROFILE", saved_profile),
            ("BL_ADAPTIVE_SAMPLING", saved_adaptive),
        ):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
