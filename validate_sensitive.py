"""Fresh sequential sensitivity experiment using the runtime comparison and confirmation rules."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import lfilter
from scipy.special import ndtr

from reliability import (
    BASE_BLOCKS,
    SENSITIVE_BLOCKS,
    SENSITIVE_POLICY,
    Policy,
    classify,
    compare_groups,
)
from validate import CATEGORIES, metrics

SPLITS = {
    "calibration": (310000, 120),
    "validation": (420000, 200),
    "test": (530000, 400),
}
METHODS = {
    "fixed": (BASE_BLOCKS, Policy()),
    "larger": (SENSITIVE_BLOCKS, Policy()),
    "sensitive": (SENSITIVE_BLOCKS, SENSITIVE_POLICY),
}
SCENARIOS = (
    "stable",
    "correlated",
    "bursty",
    "missing",
    "outage",
    "latency",
    "subtle",
    "subtle",
    "gradual",
    "substantial",
)
WINDOWS = 10


def panel(rng, size, scenario, look, target):
    output = {}
    for category in CATEGORIES:
        common = rng.normal(size=size)
        correlation = 0.58 if scenario in ("correlated", "bursty") else 0.22
        if scenario == "bursty":
            common = lfilter([0.94], [1.0, -0.34], common)
        probability = 0.90 if scenario == "correlated" else 0.96
        if look >= 3 and category == target:
            if scenario == "subtle":
                probability -= 0.11
            elif scenario == "gradual":
                probability -= min(0.45, 0.075 * (look - 2))
            elif scenario == "substantial":
                probability -= 0.44
        calls = (
            ndtr(
                correlation**0.5 * common[:, None]
                + (1 - correlation) ** 0.5 * rng.normal(size=(size, 8))
            )
            < probability
        )
        score = calls.mean(axis=1)
        if category == "Semantics":
            sim = np.clip(rng.normal(np.where(calls, 0.89, 0.34), 0.12), 0, 1)
            score = 0.6 * score + 0.4 * sim.mean(axis=1)
        delay = 5.2 + 0.08 * common + rng.normal(0, 0.04, size)
        if scenario == "latency" and look >= 3:
            delay += 0.62
        output[category, "behavior"] = score
        output[category, "latency"] = delay
    return output


def slice_panel(source, size, selected, missing=False):
    n = max(0, size - (size // 4 + 1 if missing else 0))
    return {
        key: values[:n].tolist() for key, values in source.items() if key[0] in selected
    }


def episode(seed, scenario, methods):
    rng = np.random.default_rng(seed)
    target = CATEGORIES[seed % len(CATEGORIES)]
    count = max(METHODS[name][0] for name in methods)
    ref_a, ref_b = [panel(rng, count, scenario, 0, target) for _ in range(2)]
    references = {
        name: [slice_panel(ref, count_for_method, CATEGORIES) for ref in (ref_a, ref_b)]
        for name in methods
        for count_for_method, _ in [METHODS[name]]
    }
    results: dict[str, dict[str, Any]] = {}
    for name in methods:
        size, _ = METHODS[name]
        results[name] = dict(
            seed=seed,
            scenario=scenario,
            category=target,
            method=name,
            alarm_look=None,
            status="HEALTHY",
            inconclusive_looks=0,
            baseline_calls=16 * size * len(CATEGORIES),
            screen_calls=0,
            confirm_calls=0,
            estimated_usd=0.0,
        )
    for look in range(1, WINDOWS + 1):
        initial, fresh = [panel(rng, count, scenario, look, target) for _ in range(2)]
        for method, row in results.items():
            if row["alarm_look"] is not None:
                continue
            size, policy = METHODS[method]
            a, b = references[method]
            row["screen_calls"] += size * 8 * len(CATEGORIES)
            if scenario == "outage" and look >= 3:
                row["status"] = "OPERATIONAL_DEGRADATION"
                continue
            incomplete = scenario == "missing" and look >= 3
            first = compare_groups(
                a,
                slice_panel(initial, size, CATEGORIES, incomplete),
                policy=policy,
                details=False,
            )
            status = first["status"]
            if first["signals"]:
                selected = {signal["category"] for signal in first["signals"]}
                row["confirm_calls"] += size * 8 * len(selected)
                second = compare_groups(
                    {k: v for k, v in b.items() if k[0] in selected},
                    slice_panel(fresh, size, selected, incomplete),
                    confirmation=True,
                    policy=policy,
                    details=False,
                )
                status = classify(first, second)
            if status == "CONFIRMED":
                row["alarm_look"] = look
            row["inconclusive_looks"] += int(status == "INCONCLUSIVE")
            row["status"] = status
    for row in results.values():
        row["estimated_usd"] = (
            sum(row[x] for x in ("baseline_calls", "screen_calls", "confirm_calls"))
            * 0.00015
        )
    return list(results.values())


def run(split, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "selection.json"
    source = Path(__file__)
    fingerprint = hashlib.sha256(
        source.read_bytes() + source.with_name("reliability.py").read_bytes()
    ).hexdigest()
    methods = list(METHODS)
    if split == "test":
        frozen = json.loads(manifest.read_text())
        if frozen["source"] != fingerprint:
            raise ValueError("Source changed since selection")
        methods = list(dict.fromkeys(("fixed", frozen["selected"])))
    started = time.perf_counter()
    start, n = SPLITS[split]
    rows = [
        row
        for i in range(n)
        for row in episode(start + i, SCENARIOS[i % len(SCENARIOS)], methods)
    ]
    summaries = {}
    for method in methods:
        cohort = [row for row in rows if row["method"] == method]
        summaries[method] = {
            "primary": metrics(cohort),
            "all_shifts": metrics(cohort, True),
            "scenarios": {
                s: {
                    "n": len(group),
                    "alarms_after_onset": sum(
                        (r["alarm_look"] or 0) >= 3 for r in group
                    ),
                    "final_inconclusive": sum(
                        r["status"] == "INCONCLUSIVE" for r in group
                    ),
                }
                for s in sorted(set(SCENARIOS))
                if (group := [r for r in cohort if r["scenario"] == s])
            },
        }
    if split == "validation":

        def rank(name):
            primary = summaries[name]["primary"]
            return (
                primary["recall"]["value"] >= 0.95 and primary["fpr"]["value"] <= 0.01,
                summaries[name]["all_shifts"]["f1"]["value"],
                -primary["mean_calls"],
            )

        selected = max(methods, key=rank)
        manifest.write_text(
            json.dumps(
                {
                    "source": fingerprint,
                    "selected": selected,
                    "rule": "Substantial recall and false-positive gates, then all-shift F1, then call cost",
                },
                indent=2,
            )
        )
    report = dict(
        split=split,
        n=n,
        seconds=round(time.perf_counter() - started, 2),
        methods=summaries,
    )
    (output / f"{split}.json").write_text(json.dumps(report, indent=2) + "\n")
    (output / f"{split}.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows)
    )
    print(
        split,
        n,
        {k: v["all_shifts"]["f1"]["value"] for k, v in summaries.items()},
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=SPLITS)
    parser.add_argument("--output", type=Path, default=Path("docs/final-validation"))
    args = parser.parse_args()
    run(args.split, args.output)
