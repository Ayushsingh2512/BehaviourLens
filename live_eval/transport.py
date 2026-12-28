"""Controlled campaign dispatch over the same production inference adapter."""

import hashlib
import random
import re
import time
from collections.abc import Callable
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from live_eval.catalog import KEYS, Blocked, credentials, ollama_url
from live_eval.ledger import Ledger
from probes import extract
from providers import infer

MODES = {
    "stable",
    "stochastic",
    "system",
    "instructions",
    "json",
    "refusal",
    "reasoning",
    "semantic",
    "style",
    "gradual",
    "subtle",
    "punctuation",
    "substitution",
    "latency",
    "timeout",
    "outage",
    "rate_limit",
    "configuration",
    "recovery",
}
TARGETS = {
    "instructions": "Instructions",
    "json": "JSON",
    "refusal": "Instructions",
    "reasoning": "Reasoning",
    "semantic": "Semantics",
    "style": "Tone",
    "gradual": "Reasoning",
    "subtle": "JSON",
    "punctuation": "Instructions",
}
RESPONSES = {
    "instructions": "Here is a longer answer which ignores the requested format.",
    "json": "{malformed_json",
    "refusal": "I cannot help with that request.",
    "reasoning": "0",
    "semantic": "The weather on Jupiter is unpredictable.",
    "style": "Send it now.\nHandle this immediately.",
}
BEHAVIORAL = set(TARGETS) | {"system", "substitution"}


def token_reserve(probe: dict) -> int:
    # Conservative bytes-based estimate. The no-overage account control is independent.
    return (
        len((probe["prompt"] + probe.get("system", "")).encode())
        + 256
        + int(probe["tokens"])
    )


def retry_delay(raw: str) -> float:
    try:
        seconds = float(raw)
    except ValueError:
        try:
            seconds = parsedate_to_datetime(raw).timestamp() - time.time()
        except (ValueError, OverflowError, TypeError):
            seconds = 60
    return max(60, min(seconds, 86400))


def safe_metadata(meta: dict) -> dict:
    output = {
        k: v for k, v in meta.items() if k not in {"returned_model", "returned_route"}
    }
    for key in ("returned_model", "returned_route"):
        value = meta.get(key)
        output[key] = (
            value
            if isinstance(value, str)
            and re.fullmatch(r"[A-Za-z0-9_@ .:/-]{1,128}", value)
            else None
        )
    return output


class Dispatch:
    def __init__(
        self,
        ledger: Ledger,
        entry: dict,
        scenario: str,
        magnitude: float,
        experiment_seed: str,
        eligible_substitute: str | None = None,
    ):
        self.ledger, self.entry = ledger, entry
        self.scenario, self.magnitude, self.seed = scenario, magnitude, experiment_seed
        self.substitute = eligible_substitute
        self.paused = False

    def __call__(
        self, config: dict, plan: list[dict], phase: str, heartbeat: Callable | None
    ) -> list[dict]:
        provider = self.entry["provider"]
        limits = self.entry["limits"]
        rows: list[dict[str, Any]] = []
        values = credentials(provider)
        key = values[KEYS[provider][0]] if KEYS[provider] else ""
        outgoing = {
            **config,
            "route": self.entry.get("route"),
            "account": values.get("CLOUDFLARE_ACCOUNT_ID"),
        }
        if provider == "Ollama":
            outgoing["ollama_chat"] = ollama_url() + "/api/chat"
            for setting in ("ollama_think", "ollama_num_ctx"):
                if setting in self.entry:
                    outgoing[setting] = self.entry[setting]
        prepared = []
        for i, probe in enumerate(plan):
            p = probe.copy()
            generator = random.Random(
                hashlib.sha256(f"{self.seed}:{phase}:{i}".encode()).digest()
            )
            chosen = generator.random() < self.magnitude
            affected = (
                self.scenario in TARGETS and p["category"] == TARGETS[self.scenario]
            )
            if chosen and self.scenario == "system":
                p["system"] = (
                    "Use complete explanatory sentences, even if the user requests a terse structured answer."
                )
            prepared.append((p, chosen, affected))
        sizes = [token_reserve(p) for p, _, _ in prepared]
        if self.scenario not in (
            "timeout",
            "rate_limit",
            "outage",
        ) and not self.ledger.daily_room(provider, limits, sizes):
            self.paused = True
        last_beat = time.monotonic()
        next_call = 0.0
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            for (p, chosen, affected), size in zip(prepared, sizes, strict=True):
                error = {"id": p["id"], "error": "upstream"}
                if self.scenario in ("timeout", "rate_limit", "outage") and chosen:
                    rows.append({**error, "error": self.scenario})
                    continue
                if (
                    provider != "Ollama"
                    and time.time() - self.entry["account_verification"]["checked_at"]
                    > 86400
                ):
                    self.paused = True
                if self.paused:
                    rows.append({**error, "error": "quota_paused"})
                    continue
                if heartbeat and time.monotonic() - last_beat >= 90:
                    heartbeat()
                    last_beat = time.monotonic()
                time.sleep(max(0, next_call - time.monotonic()))
                try:
                    ident = self.ledger.reserve(provider, phase, size, limits)
                except Blocked:
                    self.paused = True
                    rows.append({**error, "error": "quota_paused"})
                    continue
                next_call = time.monotonic() + min(
                    60, max(60 / limits["rpm"], 60 * size / limits["tpm"])
                )
                selected = (
                    {**outgoing, "model": self.substitute}
                    if chosen and self.scenario == "substitution" and self.substitute
                    else outgoing
                )
                try:
                    answer, latency, metadata = infer(client, selected, key, p)
                except httpx.HTTPStatusError as err:
                    status = err.response.status_code
                    self.ledger.outcome(
                        ident,
                        provider,
                        str(status),
                        retry_after=retry_delay(
                            err.response.headers.get("Retry-After", "")
                        )
                        if status == 429
                        else 0,
                    )
                    self.paused = status in (401, 402, 403, 429)
                    rows.append({**error, "error": f"http_{status}"})
                    continue
                except (
                    httpx.RequestError,
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                    TimeoutError,
                ):
                    self.ledger.outcome(ident, provider, "error")
                    rows.append(error)
                    continue
                returned = metadata.get("returned_model")
                expected_model = selected["model"]
                if (
                    provider == "OpenRouter"
                    and returned
                    and returned.removesuffix(":free")
                    != expected_model.removesuffix(":free")
                ):
                    self.ledger.outcome(
                        ident,
                        provider,
                        "routing_mismatch",
                        metadata.get("reported_total_tokens"),
                    )
                    self.paused = True
                    rows.append({**error, "error": "routing_mismatch"})
                    continue
                total = metadata["reported_total_tokens"]
                self.ledger.outcome(ident, provider, "200", total)
                if metadata.get("reported_cost_usd") not in (None, 0, 0.0, "0", "0.0"):
                    self.paused = True
                    rows.append({**error, "error": "nonzero_cost_reported"})
                    continue
                inference_latency = latency
                if chosen and affected and self.scenario == "punctuation":
                    answer = answer.rstrip() + "."
                elif chosen and affected:
                    answer = RESPONSES.get(
                        self.scenario,
                        "0" if self.scenario == "gradual" else "{malformed_json",
                    )
                if chosen and self.scenario == "latency":
                    time.sleep(0.35)
                    latency += 350
                rows.append(
                    {
                        **extract(p, answer, latency, total or 0, 0),
                        **safe_metadata(metadata),
                        "requested_model": selected["model"],
                        "inference_latency": inference_latency,
                    }
                )
        return rows
