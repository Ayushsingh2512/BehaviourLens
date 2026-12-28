"""Compare prespecified profile prefixes of a completed real Ollama campaign."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from reliability import (
    BASE_BLOCKS,
    SENSITIVE_BLOCKS,
    SENSITIVE_POLICY,
    Policy,
    classify,
    compare,
    desired_blocks,
    observations,
)


def prefix(rows, blocks):
    return [row for row in rows if row["block"] < blocks]


def replay(database, windows):
    with closing(sqlite3.connect(database)) as connection:

        def load(run):
            return {
                phase: json.loads(rows)
                for phase, rows in connection.execute(
                    "SELECT phase, rows FROM batches WHERE run = ?", (run,)
                )
            }

        baseline, *monitoring = windows
        refs = load(baseline["id"])
        initial, independent = refs["initial"], refs["reference-confirmation"]
        answers = {}
        for profile in ("fixed", "sensitivity", "adaptive"):
            ref_size = SENSITIVE_BLOCKS if profile == "sensitivity" else BASE_BLOCKS
            reference = prefix(initial, ref_size)
            if profile == "adaptive":
                sizes = desired_blocks(observations(reference))
                size = sizes.get("Instructions", BASE_BLOCKS)
            else:
                size = ref_size
            policy = SENSITIVE_POLICY if profile == "sensitivity" else Policy()
            reports = []
            for window in monitoring:
                batches = load(window["id"])
                monitor = prefix(batches["initial"], size)
                screening = compare(reference, monitor, policy=policy)
                followup = None
                status = screening["status"]
                if screening["signals"] and "confirmation" in batches:
                    followup = compare(
                        prefix(independent, ref_size),
                        prefix(batches["confirmation"], size),
                        confirmation=True,
                        policy=policy,
                    )
                    status = classify(screening, followup)
                elif screening["signals"]:
                    status = "UNVERIFIED_CONFIRMATION_NOT_COLLECTED"
                reports.append(
                    dict(
                        scenario=window["scenario"],
                        classification=status,
                        screen=screening,
                        confirmation=followup,
                    )
                )
            answers[profile] = dict(
                reference_blocks=ref_size, monitoring_blocks=size, windows=reports
            )
        return answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("campaign_rows", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    windows = [
        json.loads(line)
        for line in args.campaign_rows.read_text(encoding="utf-8").splitlines()
    ]
    result = replay(args.database, windows)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
