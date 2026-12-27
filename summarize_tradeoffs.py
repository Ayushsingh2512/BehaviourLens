"""Compute episode-level uncertainty for delay and nominal cost from frozen raw rows."""

import json
from pathlib import Path

import numpy as np


def intervals(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "ci95": None}
    rng = np.random.default_rng(42)
    observations = np.asarray(values)
    means = observations[rng.integers(0, len(values), (3000, len(values)))].mean(axis=1)
    return {
        "n": len(values),
        "mean": float(observations.mean()),
        "ci95": np.quantile(means, [0.025, 0.975]).tolist(),
    }


def summarize(path: Path) -> dict:
    all_rows = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    ]
    report = {}
    for name, exclude in [("primary", {"subtle", "gradual"}), ("all_shifts", set())]:
        rows = [row for row in all_rows if row["scenario"] not in exclude]
        delay = [
            row["alarm_look"] - 3
            for row in rows
            if (row["alarm_look"] or 0) >= 3
            and row["scenario"] in {"subtle", "gradual", "substantial"}
        ]
        report[name] = {
            "delay_windows": intervals(delay),
            "estimated_usd": intervals([row["estimated_usd"] for row in rows]),
        }
    return report


if __name__ == "__main__":
    directory = Path("docs/validation")
    report = summarize(directory / "test.jsonl")
    (directory / "tradeoffs.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
