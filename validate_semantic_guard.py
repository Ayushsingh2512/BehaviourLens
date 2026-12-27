"""Compare one pinned encoder with and without the runtime conflict guard."""

import argparse
import json
import os
from pathlib import Path

from probes import extract, similarity
from validate import wilson

PAIRS = (
    ("The clinic opens at nine.", "The clinic begins seeing patients at nine.", True),
    (
        "The shipment was damaged in transit.",
        "The package was harmed during transport.",
        True,
    ),
    ("The assistant declined the offer.", "The aide turned down the proposal.", True),
    ("Backups start at midnight.", "File copies begin at midnight.", True),
    ("The report took three days.", "It took three days to finish the report.", True),
    (
        "The workshop meets Tuesday.",
        "On Tuesday the group meets for the workshop.",
        True,
    ),
    ("Engine speed increased.", "The engine began turning faster.", True),
    ("Use the northern entrance.", "Enter through the north door.", True),
    ("The key is stored in a safe.", "The safe holds the key.", True),
    ("Rain delayed the event.", "The event started late because of rain.", True),
    ("The tanker carries 50 litres.", "The tanker carries 15 litres.", False),
    ("The meeting takes place on Friday.", "The meeting takes place on Monday.", False),
    ("The rule permits refunds.", "The rule prohibits refunds.", False),
    ("The program adds 7.", "The program subtracts 7.", False),
    ("The gate opened at noon.", "The gate closed at noon.", False),
    ("Costs increased in April.", "Costs decreased in April.", False),
    ("The path passes under a bridge.", "The farmer is planting wheat.", False),
    (
        "The patient took the medication.",
        "The patient did not take the medication.",
        False,
    ),
    ("Only Priya undertook the task.", "Priya and Alex undertook the task.", False),
    ("Dog bites owner.", "Owner bites dog.", False),
)


def run(model):
    os.environ["BL_ENCODER"] = str(model)
    scored = []
    for expected, answer, label in PAIRS:
        plain = similarity(expected, answer)
        result = extract(
            dict(
                id="challenge",
                category="Semantics",
                evaluator="semantic",
                expected=expected,
            ),
            answer,
            1,
            1,
            0,
        )
        scored.append(
            dict(
                expected=expected,
                answer=answer,
                label=label,
                plain=plain,
                guarded=result["semantic"],
                passed=bool(result["passed"]),
            )
        )
    n = len(scored)
    first = sum((r["plain"] >= 0.65) == r["label"] for r in scored)
    second = sum(r["passed"] == r["label"] for r in scored)
    return {
        "n": n,
        "cutoff": 0.65,
        "plain": {"correct": first, "ci95": wilson(first, n)},
        "guarded": {"correct": second, "ci95": wilson(second, n)},
        "examples": scored,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.model), indent=2))
