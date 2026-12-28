"""Versioned family-level inference on complete, preassigned request blocks."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil, sqrt
from typing import Any

import numpy as np
from scipy.special import stdtr, stdtrit
from scipy.stats import norm

VERSION = "family-block-v1"
LOOKS = 20
BLOCK_SIZE = 2
BASE_BLOCKS = 10
MIN_BLOCKS = 8
MAX_BLOCKS = 28
ERROR_LIMIT = 0.2
ALPHA = 0.05
# The material effect floor and advertised substantial effect differ deliberately.
FLOORS = {
    "JSON": 0.14,
    "Reasoning": 0.16,
    "Refusal": 0.16,
    "Semantics": 0.12,
    "Instructions": 0.16,
    "Tone": 0.14,
    "Grounding": 0.16,
}
SUBSTANTIAL = 0.40
POWER = 0.90
SENSITIVE_BLOCKS = 40

Key = tuple[str, str]
Rows = list[dict[str, Any]]
Groups = dict[Key, list[float]]


@dataclass(frozen=True)
class Policy:
    sequential: bool = True
    adaptive: bool = True
    confirm: bool = True
    floor_scale: float = 1.0


SENSITIVE_POLICY = Policy(floor_scale=0.5)


def observations(rows: Rows) -> Groups:
    """Each temporal block contributes one equally weighted family observation."""
    by_block: dict[tuple[str, int], Rows] = defaultdict(list)
    for row in rows:
        by_block[row["category"], row["block"]].append(row)
    groups: Groups = defaultdict(list)
    for (category, _), block in sorted(by_block.items()):
        groups.setdefault((category, "behavior"), [])
        groups.setdefault((category, "latency"), [])
        if any("error" in row for row in block):
            continue
        values = [
            0.6 * row["passed"] + 0.4 * row["semantic"]
            if row.get("semantic") is not None
            else row["passed"]
            for row in block
        ]
        groups[category, "behavior"].append(float(np.mean(values)))
        groups[category, "latency"].append(
            float(np.median(np.log1p([r["latency"] for r in block])))
        )
    return groups


def variance(values: list[float], metric: str) -> float:
    minimum = 0.025 if metric == "behavior" else 0.04
    return max(float(np.var(values, ddof=1)) if len(values) > 1 else 0, minimum**2)


def desired_blocks(reference: Groups, policy: Policy = Policy()) -> dict[str, int]:
    """Normal approximation with a conservative variance floor and fixed reference size."""
    critical = norm.isf(
        ALPHA / (2 * max(1, len(reference)) * (LOOKS if policy.sequential else 1))
    )
    planned: dict[str, int] = {}
    for (category, metric), values in reference.items():
        if not policy.adaptive or metric != "behavior":
            continue
        var = max(variance(values, metric), 0.07**2)
        allowed = (SUBSTANTIAL / (critical + norm.ppf(POWER))) ** 2
        residual = allowed - var / max(1, len(values))
        n = ceil(var / residual) if residual > 0 else MAX_BLOCKS
        planned[category] = min(MAX_BLOCKS, max(BASE_BLOCKS, n))
    return planned


def compare_groups(
    reference: Groups,
    current: Groups,
    *,
    confirmation: bool = False,
    policy: Policy = Policy(),
    details: bool = True,
) -> dict[str, Any]:
    alpha = ALPHA / (LOOKS if policy.sequential and not confirmation else 1)
    keys = sorted(reference)
    tests: list[dict[str, Any]] = []
    insufficient = not keys
    for category, metric in keys:
        a = reference[category, metric]
        b = current.get((category, metric), [])
        if min(len(a), len(b)) < MIN_BLOCKS:
            insufficient = True
            continue
        ma, mb = float(np.mean(a)), float(np.mean(b))
        change = mb - ma
        va, vb = variance(a, metric) / len(a), variance(b, metric) / len(b)
        se = sqrt(va + vb)
        df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
        p = float(2 * stdtr(df, -abs(change / se)))
        adjusted = min(1.0, p * len(keys))
        floor = (
            FLOORS.get(category, 0.16) * policy.floor_scale
            if metric == "behavior"
            else 0.35
        )
        # Simultaneous intervals at the decision threshold and a marginal 95% interval.
        radius = float(-stdtrit(df, alpha / (2 * len(keys)))) * se
        tolerance = SUBSTANTIAL if metric == "behavior" else 0.55
        material = abs(change) >= floor
        if abs(change) + radius >= tolerance:
            insufficient = True
        marginal = float(-stdtrit(df, 0.025)) * se if details else 0.0
        tests.append(
            dict(
                probe=category,
                category=category,
                metric=metric,
                baseline=ma,
                current=mb,
                effect=change,
                p=p,
                q=adjusted,
                ci=[change - marginal, change + marginal],
                simultaneous_ci=[change - radius, change + radius],
                material=material,
                floor=floor,
                n_reference=len(a),
                n_current=len(b),
            )
        )
    signals = [test for test in tests if test["q"] <= alpha and test["material"]]
    return dict(
        status="CANDIDATE"
        if signals
        else "INCONCLUSIVE"
        if insufficient
        else "HEALTHY",
        tests=tests,
        signals=signals,
        alpha=alpha,
        policy=VERSION,
    )


def quality(rows: Rows) -> str:
    if not rows or any(
        r.get("error")
        in {
            "quota_paused",
            "nonzero_cost_reported",
            "routing_mismatch",
            "campaign_requires_runner",
        }
        for r in rows
    ):
        return "INCONCLUSIVE"
    failures: dict[str, list[bool]] = defaultdict(list)
    for row in rows:
        failures[row["category"]].append("error" in row)
    if any(sum(group) / len(group) > ERROR_LIMIT for group in failures.values()):
        return "OPERATIONAL_DEGRADATION"
    return "HEALTHY"


def compare(
    base: Rows, now: Rows, *, confirmation: bool = False, policy: Policy = Policy()
) -> dict[str, Any]:
    status = quality(now)
    if status != "HEALTHY" or quality(base) != "HEALTHY":
        return dict(
            status=status if status != "HEALTHY" else "INCONCLUSIVE",
            tests=[],
            signals=[],
        )
    return {
        **compare_groups(
            observations(base),
            observations(now),
            confirmation=confirmation,
            policy=policy,
        ),
        "missing": sum("error" in r for r in now),
    }


def classify(first: dict[str, Any], second: dict[str, Any]) -> str:
    if second["status"] == "OPERATIONAL_DEGRADATION":
        return "OPERATIONAL_DEGRADATION"
    matches = {
        a["metric"]
        for a in first["signals"]
        for b in second["signals"]
        if a["category"] == b["category"]
        and a["metric"] == b["metric"]
        and a["effect"] * b["effect"] > 0
    }
    if "behavior" in matches:
        return "CONFIRMED"
    return "OPERATIONAL_DEGRADATION" if matches else "INCONCLUSIVE"
