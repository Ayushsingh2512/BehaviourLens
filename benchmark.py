import json

from detector import classify, compare
from probes import MODES, sample, standard


def evaluate(split="held-out", trials=2):
    seed = 10309 if split == "held-out" else 77
    results = []
    for i in range(trials):
        suite = [p for p in standard() if p["id"].endswith("-1")]
        ref = sample(suite, "stable", seed + i)
        for mode in MODES:
            truth = mode in ("refusal", "reasoning", "semantic", "json", "gradual")
            done = set()
            spent = 0
            confirmed_calls = 0
            for step in range(1, 6 if mode == "gradual" else 2):
                obs = sample(suite, mode, f"{seed}.{i}.{step}.a", step)
                spent += len(obs)
                first = compare(ref, obs)
                targets = {s["probe"] for s in first["signals"]}
                selected = [p for p in suite if p["id"] in targets]
                extra = sample(selected, mode, f"{seed}.{i}.{step}.b", step)
                confirmed_calls += len(extra)
                final = (
                    classify(
                        first, compare([r for r in ref if r["id"] in targets], extra)
                    )
                    if targets
                    else first["status"]
                )
                threshold = any(
                    t["metric"] == "passed" and abs(t["effect"]) >= 0.15
                    for t in first["tests"]
                )
                for method, positive in [
                    ("threshold", threshold),
                    ("statistical", first["status"] == "CANDIDATE"),
                    ("adaptive", final == "CONFIRMED"),
                ]:
                    if method in done:
                        continue
                    if positive or mode != "gradual" or step == 5:
                        done.add(method)
                        results.append(
                            dict(
                                method=method,
                                scenario=mode,
                                truth=truth,
                                positive=positive,
                                delay=step - 1 if positive and truth else None,
                                monitor=spent,
                                confirmation=confirmed_calls
                                if method == "adaptive"
                                else 0,
                                inconclusive=method == "adaptive"
                                and final == "INCONCLUSIVE",
                            )
                        )

    def metrics(rows):
        tp = sum(r["truth"] and r["positive"] for r in rows)
        pos = sum(r["positive"] for r in rows)
        actual = sum(r["truth"] for r in rows)
        delays = [r["delay"] for r in rows if r["delay"] is not None]
        return dict(
            n=len(rows),
            precision=tp / max(1, pos),
            recall=tp / max(1, actual),
            f1=2 * tp / max(1, pos + actual),
            fpr=(pos - tp) / max(1, len(rows) - actual),
            delay=sum(delays) / len(delays) if delays else None,
            inconclusive=sum(r["inconclusive"] for r in rows) / len(rows),
            monitor=sum(r["monitor"] for r in rows),
            confirmation=sum(r["confirmation"] for r in rows),
            usd=0,
        )

    return dict(
        split=split,
        seed=seed,
        trials=trials,
        methods={
            m: metrics([r for r in results if r["method"] == m])
            for m in ["threshold", "statistical", "adaptive"]
        },
        categories={
            mode: metrics(
                [
                    r
                    for r in results
                    if r["method"] == "adaptive" and r["scenario"] == mode
                ]
            )
            for mode in MODES
        },
    )


if __name__ == "__main__":
    print(json.dumps([evaluate(s, 5) for s in ("calibration", "held-out")], indent=2))
