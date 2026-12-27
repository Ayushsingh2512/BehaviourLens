"""Freeze the validation winner from methods eligible for deployment."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from validate import METHODS

OUT = Path("docs/validation")


def freeze():
    if (OUT / "test.json").exists():
        raise RuntimeError(
            "Held-out results already exist. Use a fresh split for a new selection."
        )
    report = json.loads((OUT / "validation.json").read_text())["methods"]
    eligible = [name for name, policy in METHODS.items() if policy.confirm]

    def rank(method):
        row = report[method]["primary"]
        meets = row["recall"]["value"] >= 0.95 and row["fpr"]["value"] <= 0.01
        return (
            meets,
            row["f1"]["value"],
            report[method]["all_shifts"]["f1"]["value"],
            -row["mean_calls"],
            METHODS[method].adaptive,
        )

    selected = max(eligible, key=rank)
    sources = Path("validate.py").read_bytes() + Path("reliability.py").read_bytes()
    manifest = dict(
        selected=selected,
        source_sha256=hashlib.sha256(sources).hexdigest(),
        policy=asdict(METHODS[selected]),
        eligible=eligible,
        rule="By recall and FPR gate, substantial F1, all-shift F1, fewer calls, then adaptive",
    )
    (OUT / "selection.json").write_text(json.dumps(manifest, indent=2))
    print(selected, flush=True)


if __name__ == "__main__":
    freeze()
