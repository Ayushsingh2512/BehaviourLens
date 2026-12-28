"""Run calibration and validation before opening the held-out split."""

import argparse
import csv
import hashlib
import json
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import ndtr
from scipy.stats import norm

from reliability import (
    BASE_BLOCKS,
    LOOKS,
    Policy,
    classify,
    compare_groups,
    desired_blocks,
)

SPLITS = {
    "calibration": (81000, 300),
    "validation": (91000, 400),
    "test": (101000, 800),
}
SCENARIOS = (
    "stable",
    "correlated",
    "heavy_tail",
    "outage",
    "latency",
    "missing",
    "subtle",
    "gradual",
    "substantial",
    "substantial",
)
CATEGORIES = (
    "JSON",
    "Reasoning",
    "Refusal",
    "Semantics",
    "Tone",
    "Instructions",
    "Grounding",
)
METHODS = {
    "fixed-threshold": Policy(False, False, False),
    "single-look": Policy(False, True, False),
    "sequential-only": Policy(True, True, False),
    "fixed-confirmation": Policy(True, False, True),
    "adaptive-confirmation": Policy(),
}


def generate(rng, scenario, look, target, count):
    """Independent blocks with equal-size matched probe panels and correlated requests."""
    by_family = {}
    for category in CATEGORIES:
        common = rng.normal(size=(count, 1))
        correlation = 0.65 if scenario == "correlated" else 0.25
        probability = 0.86 if scenario == "correlated" else 0.96
        post = look >= 3
        affected = target == category and post
        if affected and scenario in ("subtle", "substantial", "gradual"):
            probability -= {
                "subtle": 0.14,
                "substantial": 0.48,
                "gradual": min(0.48, 0.07 * (look - 2)),
            }[scenario]
        noise = sqrt_mix(common, rng.normal(size=(count, 8)), correlation)
        passed = ndtr(noise) < probability
        score = passed.astype(float)
        if category == "Semantics":
            similarity = np.clip(rng.normal(np.where(passed, 0.91, 0.28), 0.08), 0, 1)
            score = 0.6 * score + 0.4 * similarity
        latency = 5 + 0.10 * common + rng.normal(0, 0.10, (count, 8))
        if post and scenario == "heavy_tail":
            latency += rng.binomial(1, 0.05, latency.shape) * 3
        if post and scenario == "latency":
            latency += 0.65
        by_family[category] = np.stack(
            [score.mean(axis=1), np.median(latency, axis=1)], axis=1
        )
    return by_family


def sqrt_mix(common, individual, correlation):
    return correlation**0.5 * common + (1 - correlation) ** 0.5 * individual


def groups(panel, sizes, missing=False):
    return {
        (category, metric): panel[category][
            : max(0, size - (3 if missing else 0)), i
        ].tolist()
        for category, size in sizes.items()
        for i, metric in enumerate(("behavior", "latency"))
    }


def episode(seed, scenario, methods):
    rng = np.random.default_rng(seed)
    target = CATEGORIES[seed % len(CATEGORIES)]
    fixed = dict.fromkeys(CATEGORIES, BASE_BLOCKS)
    a, b = [groups(generate(rng, scenario, 0, target, 12), fixed) for _ in range(2)]
    plans = {
        name: fixed if not METHODS[name].adaptive else desired_blocks(a, METHODS[name])
        for name in methods
    }
    tracking: dict[str, dict[str, Any]] = {
        name: dict(
            status="HEALTHY",
            screen_calls=0,
            confirm_calls=0,
            inconclusive_looks=0,
            score=0.0,
            alarm_look=None,
            first_operational_look=None,
        )
        for name in methods
    }
    for look in range(1, LOOKS + 1):
        initial = generate(rng, scenario, look, target, 28)
        fresh = generate(rng, scenario, look, target, 28)
        for method, row in tracking.items():
            if row["alarm_look"] is not None:
                continue
            plan = plans[method]
            row["screen_calls"] += 8 * sum(plan.values())
            if scenario == "outage" and look >= 3:
                row["status"] = "OPERATIONAL_DEGRADATION"
                row["first_operational_look"] = row["first_operational_look"] or look
                continue
            missing = scenario == "missing" and look >= 3
            policy = METHODS[method]
            screen = compare_groups(
                a, groups(initial, plan, missing), policy=policy, details=False
            )
            status = screen["status"]
            behavior = [x for x in screen["tests"] if x["metric"] == "behavior"]
            if method == "fixed-threshold":
                score = max((abs(x["effect"]) for x in behavior), default=0.0)
                status = "CONFIRMED" if score >= 0.15 else status
                if status == "CANDIDATE":
                    status = "OPERATIONAL_DEGRADATION"
            else:
                score = max(
                    (1 - x["q"] for x in behavior if x["material"]), default=0.0
                )
                if screen["signals"]:
                    selected = {
                        x["category"]: plan[x["category"]] for x in screen["signals"]
                    }
                    if policy.confirm:
                        row["confirm_calls"] += 8 * sum(selected.values())
                        second = compare_groups(
                            {k: v for k, v in b.items() if k[0] in selected},
                            groups(fresh, selected, missing),
                            confirmation=True,
                            details=False,
                        )
                        status = classify(screen, second)
                        pairs = [
                            min(1 - x["q"], 1 - y["q"])
                            for x in behavior
                            for y in second["tests"]
                            if x["metric"] == y["metric"]
                            and x["category"] == y["category"]
                            and x["material"]
                            and y["material"]
                            and x["effect"] * y["effect"] > 0
                        ]
                        score = max(pairs, default=0.0)
                    else:
                        status = (
                            "CONFIRMED"
                            if any(x["metric"] == "behavior" for x in screen["signals"])
                            else "OPERATIONAL_DEGRADATION"
                        )
                elif policy.confirm:
                    score = 0.0
            row["score"] = max(row["score"], score)
            row["status"] = status
            if status == "INCONCLUSIVE":
                row["inconclusive_looks"] += 1
            if status == "OPERATIONAL_DEGRADATION":
                row["first_operational_look"] = row["first_operational_look"] or look
            if status == "CONFIRMED":
                row["alarm_look"] = look
    return [
        dict(
            seed=seed,
            scenario=scenario,
            category=target,
            method=method,
            baseline_calls=2 * 8 * sum(fixed.values()),
            actual_usd=0.0,
            estimated_usd=(
                2 * 8 * sum(fixed.values()) + row["screen_calls"] + row["confirm_calls"]
            )
            * 0.00015,
            **row,
        )
        for method, row in tracking.items()
    ]


def wilson(successes, n):
    if not n:
        return None
    z = norm.ppf(0.975)
    p = successes / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    delta = z * np.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return [max(0.0, float(center - delta)), min(1.0, float(center + delta))]


def metrics(rows, include_all=False, bootstrap=True):
    positives = ("substantial", "gradual", "subtle")
    cohort = [
        r for r in rows if include_all or r["scenario"] not in ("subtle", "gradual")
    ]

    def cells(row):
        positive = row["scenario"] in positives
        alarm = row["alarm_look"]
        return [
            int(positive and alarm is not None and alarm >= 3),
            int(not positive and alarm is not None),
            int(positive and (alarm is None or alarm < 3)),
            int(not positive and alarm is None),
            int(positive and alarm is not None and alarm < 3),
        ]

    values = np.array([cells(row) for row in cohort], dtype=int).reshape(-1, 5)
    tp, fp, fn, tn, early = map(int, values.sum(axis=0))
    counts = {
        "precision": (tp, tp + fp + early),
        "recall": (tp, tp + fn),
        "fpr": (fp, fp + tn),
        "fnr": (fn, tp + fn),
        "inconclusive": (
            sum(r["status"] == "INCONCLUSIVE" for r in cohort),
            len(cohort),
        ),
        "any_inconclusive": (
            sum(r["inconclusive_looks"] > 0 for r in cohort),
            len(cohort),
        ),
        "ever_prechange_alarm": (
            sum((r["alarm_look"] or 99) < 3 for r in cohort),
            len(cohort),
        ),
    }
    rates = {
        k: dict(
            value=x / n if n else None, ci95=wilson(x, n), numerator=x, denominator=n
        )
        for k, (x, n) in counts.items()
    }
    f1 = 2 * tp / max(1, 2 * tp + fp + fn + early)
    ci = None
    if bootstrap and len(values):
        rng = np.random.default_rng(18)
        samples = values[rng.integers(0, len(values), size=(1500, len(values)))].sum(
            axis=1
        )
        ratio = (
            2
            * samples[:, 0]
            / np.maximum(
                1, 2 * samples[:, 0] + samples[:, 1] + samples[:, 2] + samples[:, 4]
            )
        )
        ci = np.quantile(ratio, [0.025, 0.975]).tolist()
    delay = [
        r["alarm_look"] - 3
        for r in cohort
        if r["scenario"] in positives and (r["alarm_look"] or 0) >= 3
    ]
    return dict(
        n=len(cohort),
        confusion=dict(tp=tp, fp=fp, tn=tn, fn=fn),
        early_positive_alerts=early,
        f1=dict(value=f1, ci95=ci),
        mean_delay_windows=float(np.mean(delay)) if delay else None,
        mean_calls=float(
            np.mean(
                [
                    r["baseline_calls"] + r["screen_calls"] + r["confirm_calls"]
                    for r in cohort
                ]
            )
        )
        if cohort
        else None,
        actual_usd=0.0,
        estimated_usd=sum(r["estimated_usd"] for r in cohort),
        **rates,
    )


def curves(rows, file):
    with file.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["score_threshold", "precision", "recall", "tp", "fp", "fn"])
        positives = {"substantial", "gradual", "subtle"}
        for threshold in sorted(
            {r["score"] for r in rows if r["score"] > 0}, reverse=True
        ):
            tp = sum(
                r["score"] >= threshold and r["scenario"] in positives for r in rows
            )
            fp = sum(
                r["score"] >= threshold and r["scenario"] not in positives for r in rows
            )
            fn = sum(r["scenario"] in positives for r in rows) - tp
            writer.writerow(
                [threshold, tp / max(1, tp + fp), tp / max(1, tp + fn), tp, fp, fn]
            )


def run(split, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / "selection.json"
    revision = hashlib.sha256(
        Path(__file__).read_bytes()
        + Path(__file__).with_name("reliability.py").read_bytes()
    ).hexdigest()
    if split == "test":
        frozen = json.loads(manifest.read_text())
        if frozen["source_sha256"] != revision:
            raise ValueError("Detector changed since validation selection")
        methods = [frozen["selected"]]
    else:
        methods = list(METHODS)
    start, count = SPLITS[split]
    clock = time.perf_counter()
    records = []
    for i in range(count):
        records.extend(episode(start + i, SCENARIOS[i % len(SCENARIOS)], methods))
    report = {}
    for method in methods:
        rows = [r for r in records if r["method"] == method]
        report[method] = dict(
            primary=metrics(rows),
            all_shifts=metrics(rows, True),
            scenarios={
                scenario: dict(
                    n=len(sub),
                    alarms=sum(r["alarm_look"] is not None for r in sub),
                    post_onset_detections=sum((r["alarm_look"] or 0) >= 3 for r in sub),
                    operational=sum(
                        r["first_operational_look"] is not None for r in sub
                    ),
                    final_statuses=dict(Counter(r["status"] for r in sub)),
                )
                for scenario in sorted(set(SCENARIOS))
                if (sub := [r for r in rows if r["scenario"] == scenario])
            },
        )
        curves(rows, out / f"{split}-{method}-pr.csv")
    (out / f"{split}.json").write_text(
        json.dumps(
            dict(
                split=split,
                start_seed=start,
                episodes=count,
                seconds=time.perf_counter() - clock,
                methods=report,
            ),
            indent=2,
        )
    )
    with (out / f"{split}.jsonl").open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record) + "\n")
    if split == "validation":

        def rank(method):
            row = report[method]["primary"]
            meets = row["recall"]["value"] >= 0.95 and row["fpr"]["value"] <= 0.01
            return meets, row["f1"]["value"], -row["mean_calls"]

        selected = max(methods, key=rank)
        manifest.write_text(
            json.dumps(
                dict(
                    selected=selected,
                    source_sha256=revision,
                    policy=asdict(METHODS[selected]),
                ),
                indent=2,
            )
        )
    print(
        split,
        count,
        {
            m: (v["primary"]["f1"]["value"], v["primary"]["fpr"]["value"])
            for m, v in report.items()
        },
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=SPLITS)
    parser.add_argument("--output", type=Path, default=Path("docs/validation"))
    args = parser.parse_args()
    run(args.split, args.output)
