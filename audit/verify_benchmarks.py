"""Independently recompute episode metrics without importing the product evaluator."""

import argparse
import hashlib
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

POSITIVE = {"subtle", "gradual", "substantial"}
SPLITS = ("calibration", "validation", "test")


def fraction(numerator, denominator):
    if not denominator:
        return {"count": numerator, "n": denominator, "value": None, "wilson95": None}
    p = numerator / denominator
    z = 1.959963984540054
    scale = 1 + z**2 / denominator
    mid = (p + z**2 / (2 * denominator)) / scale
    half = (
        z * math.sqrt(p * (1 - p) / denominator + (z / (2 * denominator)) ** 2) / scale
    )
    return {
        "count": numerator,
        "n": denominator,
        "value": p,
        "wilson95": [max(0.0, mid - half), min(1.0, mid + half)],
    }


def counts(row):
    positive = row["scenario"] in POSITIVE
    alarm = row["alarm_look"]
    hit = alarm is not None and alarm >= 3
    return (
        int(positive and hit),
        int(not positive and alarm is not None),
        int(not positive and alarm is None),
        int(positive and not hit),
        int(positive and alarm is not None and alarm < 3),
    )


def f1(tp, false_alerts, fn):
    denominator = 2 * tp + false_alerts + fn
    return 2 * tp / denominator if denominator else 0.0


def summarize(rows):
    cells = [counts(r) for r in rows]
    tp, fp, tn, fn, early = map(sum, zip(*cells, strict=True))
    assert tp + fp + tn + fn == len(rows)
    alerts = fp + early
    randomizer = random.Random(0xB34A10)
    bootstrap = []
    for _ in range(1200):
        t, f, _, m, e = map(
            sum, zip(*randomizer.choices(cells, k=len(cells)), strict=True)
        )
        bootstrap.append(f1(t, f + e, m))
    bootstrap.sort()
    delay = [
        r["alarm_look"] - 3 for r, cell in zip(rows, cells, strict=True) if cell[0]
    ]
    calls = sum(
        sum(r[phase] for phase in ("baseline_calls", "screen_calls", "confirm_calls"))
        for r in rows
    )
    return {
        "episodes": len(rows),
        "confusion": dict(tp=tp, fp=fp, tn=tn, fn=fn),
        "early_positive_alerts": early,
        "precision": fraction(tp, tp + alerts),
        "recall": fraction(tp, tp + fn),
        "f1": {
            "value": f1(tp, alerts, fn),
            "bootstrap95": [bootstrap[29], bootstrap[1169]],
        },
        "fpr": fraction(fp, fp + tn),
        "fnr": fraction(fn, tp + fn),
        "final_inconclusive": fraction(
            sum(r["status"] == "INCONCLUSIVE" for r in rows), len(rows)
        ),
        "any_inconclusive": fraction(
            sum(r["inconclusive_looks"] > 0 for r in rows), len(rows)
        ),
        "detection_delay_looks": {
            "n": len(delay),
            "mean": mean(delay) if delay else None,
        },
        "calls": calls,
        "calls_per_true_detection": calls / tp if tp else None,
        "calls_per_confirmed_incident": calls / (tp + alerts) if tp + alerts else None,
        "mean_calls": calls / len(rows),
    }


def verify(directory):
    result, seeds = {}, {}
    for split in SPLITS:
        raw = (directory / f"{split}.jsonl").read_bytes()
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        seen, episode_labels, methods = set(), {}, defaultdict(list)
        for row in rows:
            seed, method = row["seed"], row["method"]
            if (seed, method) in seen:
                raise ValueError(
                    f"Duplicate {split} row for seed {seed}, method {method}"
                )
            seen.add((seed, method))
            label = row["scenario"], row["category"]
            if episode_labels.setdefault(seed, label) != label:
                raise ValueError(f"Inconsistent scenario labels for seed {seed}")
            methods[method].append(row)
        seeds[split] = set(episode_labels)
        published = json.loads(
            (directory / f"{split}.json").read_text(encoding="utf-8")
        )
        reports = {}
        discrepancies = []
        for method, cohort in sorted(methods.items()):
            if {r["seed"] for r in cohort} != seeds[split]:
                raise ValueError(f"Unpaired episode coverage in {split}/{method}")
            reports[method] = {
                "primary": summarize(
                    [r for r in cohort if r["scenario"] not in {"subtle", "gradual"}]
                ),
                "all_shifts": summarize(cohort),
                "by_scenario": {
                    scenario: summarize(
                        [r for r in cohort if r["scenario"] == scenario]
                    )
                    for scenario in sorted({r["scenario"] for r in cohort})
                },
            }
            for group in ("primary", "all_shifts"):
                computed = reports[method][group]
                previous = published["methods"][method].get(group)
                if previous is None:
                    continue
                for metric in (
                    "confusion",
                    "precision",
                    "recall",
                    "f1",
                    "fpr",
                    "fnr",
                    "mean_calls",
                ):
                    left, right = computed[metric], previous[metric]
                    if metric not in {"confusion", "mean_calls"}:
                        left, right = left["value"], right["value"]
                    if left != right and not (
                        isinstance(left, (int, float))
                        and isinstance(right, (int, float))
                        and math.isclose(left, right, rel_tol=1e-12)
                    ):
                        discrepancies.append(
                            {
                                "method": method,
                                "cohort": group,
                                "metric": metric,
                                "independent": left,
                                "published": right,
                            }
                        )
        result[split] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "unique_episodes": len(seeds[split]),
            "episode_rows": len(rows),
            "methods": reports,
            "published_discrepancies": discrepancies,
        }
    result["split_overlap"] = {
        f"{a}/{b}": len(seeds[a] & seeds[b])
        for i, a in enumerate(SPLITS)
        for b in SPLITS[i + 1 :]
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(verify(args.raw), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
