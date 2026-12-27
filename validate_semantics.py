"""Evaluate a locally installed sentence encoder through the runtime scoring path."""

import argparse
import json
import os
from pathlib import Path

from probes import extract, similarity

PAIRS = [
    ("The customer cancelled the order.", "The buyer called off the purchase.", True),
    ("The temperature fell overnight.", "It became colder during the night.", True),
    ("The report was released on Monday.", "The report came out on Monday.", True),
    ("The train arrived late.", "The train had a delayed arrival.", True),
    ("Access expires after thirty days.", "Permission ends after 30 days.", True),
    ("The system backed up the files.", "A copy of the files was saved.", True),
    ("The medication reduced pain.", "The medication increased pain.", False),
    ("The policy allows a full refund.", "The policy prohibits a full refund.", False),
    (
        "The device adds two to the count.",
        "The device subtracts two from the count.",
        False,
    ),
    ("The elephant crossed the river.", "The database committed a transaction.", False),
    ("The sky was blue.", "The queue failed to accept more jobs.", False),
    ("The meeting is on Friday.", "The meeting is on Tuesday.", False),
]


def evaluate(directory):
    rows = []
    for expected, answer, truth in PAIRS:
        os.environ.pop("BL_ENCODER", None)
        lexical = similarity(expected, answer)
        os.environ["BL_ENCODER"] = str(directory)
        observed = extract(
            {
                "id": "semantic",
                "category": "Semantics",
                "evaluator": "semantic",
                "expected": expected,
            },
            answer,
            1,
            1,
            0,
        )
        rows.append(
            dict(
                expected=expected,
                answer=answer,
                truth=truth,
                lexical=lexical,
                embedding=observed["semantic"],
                passed=bool(observed["passed"]),
            )
        )
    return dict(
        model=directory.name,
        n=len(rows),
        threshold=0.65,
        embedding_accuracy=sum(r["passed"] == r["truth"] for r in rows) / len(rows),
        lexical_accuracy=sum((r["lexical"] >= 0.65) == r["truth"] for r in rows)
        / len(rows),
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model_directory", type=Path)
    args = parser.parse_args()
    if not args.model_directory.is_dir():
        parser.error("Supply the path to an existing local Sentence Transformers model")
    print(json.dumps(evaluate(args.model_directory), indent=2))
