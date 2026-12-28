"""Freeze audit scenarios before dispatch and evaluate the current detector on them."""

import argparse
import json
import math
import random
from pathlib import Path

from reliability import Policy, classify, compare, quality

SCENARIOS = (
    "stable",
    "subtle",
    "substantial",
    "gradual",
    "temporary",
    "correlated",
    "outage",
    "configuration",
    "budget",
    "recovery",
    "latency",
)
FAMILIES = ("Instructions", "JSON")
SETTINGS = {"fixed": (10, Policy()), "sensitive": (40, Policy(floor_scale=0.5))}
LOOKS = 8


def generate(rng, blocks, scenario, look):
    rows = []
    latent = 0.0
    for block in range(blocks):
        latent = (0.86 if scenario == "correlated" else 0.0) * latent + rng.gauss(
            0, 0.09
        )
        for family in FAMILIES:
            drop = 0.0
            if family == "JSON" and look >= 3:
                drop = {
                    "subtle": 0.13,
                    "substantial": 0.47,
                    "gradual": 0.08 * (look - 2),
                    "temporary": 0.48 if look == 3 else 0,
                    "recovery": 0.48 if look <= 4 else 0,
                }.get(scenario, 0.0)
            for repetition in range(2):
                row = {
                    "id": f"{family}-{repetition}",
                    "block": block,
                    "category": family,
                }
                if scenario == "outage" and look >= 3 and rng.random() < 0.8:
                    rows.append({**row, "error": "timeout"})
                else:
                    factor = 0.75 if scenario == "latency" and look >= 3 else 0.0
                    rows.append(
                        {
                            **row,
                            "passed": int(rng.random() < 0.94 - drop + latent),
                            "latency": math.exp(5.2 + factor + rng.gauss(0, 0.10)),
                        }
                    )
    return rows


def evaluate(seed, scenario, method):
    blocks, policy = SETTINGS[method]
    rng = random.Random(seed)
    ref_a, ref_b = (generate(rng, blocks, scenario, 0) for _ in range(2))
    records = []
    for look in range(1, LOOKS + 1):
        if look >= 3 and scenario in {"configuration", "budget"}:
            status = "CONFIG_CHANGED" if scenario == "configuration" else quality([])
            records.append(
                {"look": look, "stage": "fixture_gate", "status": status, "calls": 0}
            )
            continue
        monitor = generate(rng, blocks, scenario, look)
        confirmation_look = look + 1 if scenario == "temporary" else look
        follow_up = generate(rng, blocks, scenario, confirmation_look)
        first = compare(ref_a, monitor, policy=policy)
        record = {
            "look": look,
            "stage": "comparison",
            "screen": first["status"],
            "status": first["status"],
            "calls": len(monitor),
        }
        if first["signals"]:
            targets = {signal["category"] for signal in first["signals"]}
            matching = [row for row in follow_up if row["category"] in targets]
            second = compare(
                [row for row in ref_b if row["category"] in targets],
                matching,
                confirmation=True,
                policy=policy,
            )
            record.update(
                confirmation=second["status"],
                status=classify(first, second),
                calls=len(monitor) + len(matching),
            )
        records.append(record)
    return {
        "seed": seed,
        "scenario": scenario,
        "method": method,
        "looks": records,
        "baseline_calls": len(ref_a) + len(ref_b),
    }


def run(output, repeats):
    with output.open("w", encoding="utf-8") as stream:
        for number, scenario in enumerate(SCENARIOS):
            for iteration in range(repeats):
                seed = 820_000 + number * 1000 + iteration
                for method in SETTINGS:
                    stream.write(json.dumps(evaluate(seed, scenario, method)) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    run(args.output, args.repeats)
