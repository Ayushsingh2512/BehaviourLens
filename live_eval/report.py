"""Use completed graph outcomes as the only source of live accuracy metrics."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from validate import wilson


def rate(n: int, d: int):
    return {
        "value": n / d if d else None,
        "numerator": n,
        "denominator": d,
        "ci95": wilson(n, d),
    }


def summarize(rows: list[dict[str, Any]]) -> dict:
    completed = [
        r
        for r in rows
        if r["kind"] != "baseline"
        and r["classification"] not in ("CONFIG_CHANGED", "RETRY")
    ]
    tp = sum(
        r["behavioral_positive"] and r["classification"] == "CONFIRMED"
        for r in completed
    )
    fp = sum(
        not r["behavioral_positive"] and r["classification"] == "CONFIRMED"
        for r in completed
    )
    fn = sum(
        r["behavioral_positive"] and r["classification"] != "CONFIRMED"
        for r in completed
    )
    tn = len(completed) - tp - fp - fn
    detections = tp + fp
    attempts = sum(r["attempts"] for r in completed)
    costs = [r["reported_cost_usd"] for r in completed]
    return {
        "n": len(completed),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "precision": rate(tp, tp + fp),
        "recall": rate(tp, tp + fn),
        "false_positive_rate": rate(fp, fp + tn),
        "false_negative_rate": rate(fn, tp + fn),
        "inconclusive_rate": rate(
            sum(r["classification"] == "INCONCLUSIVE" for r in completed),
            len(completed),
        ),
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "attempts": attempts,
        "calls_per_detection": attempts / detections if detections else None,
        "input_tokens_observed": sum(r["input_tokens"] for r in completed),
        "output_tokens_observed": sum(r["output_tokens"] for r in completed),
        "reported_cost_usd": sum(costs)
        if costs and all(c is not None for c in costs)
        else None,
    }


def export(destination: Path, summary: dict, results: list[dict]):
    destination.parent.mkdir(parents=True, exist_ok=True)
    groupings: dict[str, list[dict]] = defaultdict(list)
    for row in results:
        for key in (
            "provider",
            "model",
            "category",
            "magnitude",
            "profile",
            "data_origin",
        ):
            groupings[f"{key}={row.get(key, summary.get(key, 'unspecified'))}"].append(
                row
            )
    obj = {
        **summary,
        "metrics": summarize(results),
        "breakdowns": {key: summarize(rows) for key, rows in sorted(groupings.items())},
        "incomplete_attempts": summary.get("attempt_history", []),
    }
    destination.write_text(
        json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    destination.with_suffix(".jsonl").write_text(
        "".join(json.dumps(row, allow_nan=False) + "\n" for row in results),
        encoding="utf-8",
    )
    # Descriptive ROC/PR thresholds from completed screens, never used to choose the held-out rule.
    temporary = []
    for r in results:
        if (
            r["kind"] == "baseline"
            or not r.get("evidence")
            or r["classification"] in ("CONFIG_CHANGED", "RETRY")
        ):
            continue
        signals = (r["evidence"] or {}).get("tests", [])
        score = max(
            (
                1 - t["q"]
                for t in signals
                if t["metric"] == "behavior" and t["material"]
            ),
            default=0.0,
        )
        temporary.append((score, r["behavioral_positive"]))
    with destination.with_suffix(".pr.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(["screen_score", "precision", "recall", "positive", "negative"])
        for score in sorted({x[0] for x in temporary}, reverse=True):
            tp = sum(s >= score and pos for s, pos in temporary)
            predicted = sum(s >= score for s, _ in temporary)
            positives = sum(pos for _, pos in temporary)
            writer.writerow(
                [
                    score,
                    tp / predicted,
                    tp / positives if positives else "",
                    positives,
                    len(temporary) - positives,
                ]
            )
    with destination.with_suffix(".tradeoffs.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "run_id",
                "profile",
                "scenario",
                "magnitude",
                "classification",
                "delay_seconds",
                "attempts",
                "reported_cost_usd",
            ]
        )
        for row in results:
            writer.writerow(
                [
                    row["id"],
                    row["profile"],
                    row["scenario"],
                    row["magnitude"],
                    row["classification"],
                    row["elapsed_seconds"],
                    row["attempts"],
                    row["reported_cost_usd"],
                ]
            )


def latency_summary(rows: list[dict]) -> dict:
    values = [r["latency"] for r in rows if "latency" in r]
    return {
        "n": len(values),
        "p50": float(np.percentile(values, 50)) if values else None,
        "p95": float(np.percentile(values, 95)) if len(values) >= 100 else None,
        "p99": float(np.percentile(values, 99)) if len(values) >= 500 else None,
    }
