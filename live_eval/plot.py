"""Render nonempty live campaign exports. No synthetic filler is generated."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt


def plot(paths: list[Path], output: Path) -> int:
    output.mkdir(parents=True, exist_ok=True)
    matrix_fig, matrix_axes = plt.subplots(
        1, len(paths), squeeze=False, figsize=(4 * len(paths), 3.7)
    )
    curve_fig, curve = plt.subplots(figsize=(6.5, 4.8))
    delay_fig, delay = plt.subplots(figsize=(7, 4.8))
    cost_fig, cost = plt.subplots(figsize=(6.5, 4.8))
    count = 0
    for index, path in enumerate(paths):
        data = json.loads(path.read_text(encoding="utf-8"))
        metrics = data["metrics"]
        ax = matrix_axes[0][index]
        if not metrics["n"]:
            ax.set_axis_off()
            continue
        count += 1
        name = f"{data['model']} · {data['profile']}"
        c = metrics["confusion"]
        matrix = [[c["tn"], c["fp"]], [c["fn"], c["tp"]]]
        ax.imshow(matrix, cmap="Blues")
        ax.set_xticks([0, 1], ["No alert", "Alert"])
        ax.set_yticks([0, 1], ["Negative", "Positive"])
        ax.set_title(name)
        for y, row in enumerate(matrix):
            for x, value in enumerate(row):
                ax.text(x, y, str(value), ha="center", va="center")
        with path.with_suffix(".pr.csv").open(encoding="utf-8") as stream:
            pairs = [
                (float(r["recall"]), float(r["precision"]))
                for r in csv.DictReader(stream)
                if r["recall"]
            ]
        if pairs:
            curve.step(
                [x for x, _ in pairs], [y for _, y in pairs], where="post", label=name
            )
        with path.with_suffix(".tradeoffs.csv").open(encoding="utf-8") as trade_stream:
            seconds = [
                float(r["delay_seconds"])
                for r in csv.DictReader(trade_stream)
                if r["classification"] == "CONFIRMED" and r["delay_seconds"]
            ]
        if seconds:
            delay.hist(seconds, alpha=0.55, label=name)
        if metrics["f1"] is not None:
            cost.scatter(metrics["attempts"] / metrics["n"], metrics["f1"], label=name)
    if count:
        matrix_fig.tight_layout()
        matrix_fig.savefig(output / "confusion.svg")
        for figure, axes, title, x_label, y_label, file in [
            (
                curve_fig,
                curve,
                "Screening precision and recall",
                "Recall",
                "Precision",
                "precision-recall",
            ),
            (
                delay_fig,
                delay,
                "Confirmed investigation elapsed time",
                "Seconds from first attempt",
                "Count",
                "delay",
            ),
            (
                cost_fig,
                cost,
                "Request cost and accuracy",
                "Attempts per monitoring window",
                "F1",
                "calls-vs-f1",
            ),
        ]:
            if axes.has_data():
                axes.set(title=title, xlabel=x_label, ylabel=y_label)
                axes.legend()
                figure.tight_layout()
                figure.savefig(output / (file + ".svg"))
    plt.close("all")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".live-eval/plots"))
    opts = parser.parse_args()
    if not plot(opts.reports, opts.output):
        print("No completed live-monitoring rows to plot")
