"""Render descriptive precision-recall curves from one completed split."""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt


def plot(directory: Path, split: str) -> None:
    figure, axes = plt.subplots(figsize=(7.6, 5.2), layout="constrained")
    for source in sorted(directory.glob(f"{split}-*-pr.csv")):
        with source.open(encoding="utf-8") as stream:
            curve = list(csv.DictReader(stream))
        label = (
            source.stem.removeprefix(split + "-").removesuffix("-pr").replace("-", " ")
        )
        axes.step(
            [float(row["recall"]) for row in curve],
            [float(row["precision"]) for row in curve],
            where="post",
            label=label,
        )
    axes.set(
        xlim=(0, 1.02),
        ylim=(0, 1.02),
        xlabel="Recall",
        ylabel="Precision",
        title=f"BehaviourLens · {split} precision–recall",
    )
    axes.grid(alpha=0.18)
    axes.legend(loc="lower left", frameon=False)
    figure.savefig(directory / f"{split}-precision-recall.svg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["calibration", "validation", "test"])
    parser.add_argument("--directory", default=Path("docs/validation"), type=Path)
    args = parser.parse_args()
    plot(args.directory, args.split)
