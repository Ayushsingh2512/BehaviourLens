"""Pure comparison. Callers supply only observations and configuration hashes."""

import numpy as np
from scipy.spatial.distance import jensenshannon
from scipy.stats import false_discovery_control, fisher_exact, ks_2samp, linregress

FLOORS = {
    "passed": 0.2,
    "refusal": 0.2,
    "semantic": 0.2,
    "polite": 0.25,
    "lines": 1.0,
    "tokens": 3.0,
    "latency": 90.0,
}


def quality(rows: list) -> str:
    if not rows or sum("error" in r for r in rows) / len(rows) > 0.2:
        return "OPERATIONAL_DEGRADATION"
    return "HEALTHY"


def compare(base: list, now: list, compatible: bool = True) -> dict:
    result: dict = {
        "status": "HEALTHY",
        "tests": [],
        "signals": [],
        "missing": sum("error" in r for r in now),
    }
    if not compatible:
        return {**result, "status": "CONFIG_CHANGED"}
    if any(quality(rows) != "HEALTHY" for rows in (base, now)):
        return {**result, "status": "OPERATIONAL_DEGRADATION"}
    tests = result["tests"]
    short = False
    for pid in sorted({r["id"] for r in base + now}):
        groups = [
            [r for r in rows if r["id"] == pid and "error" not in r]
            for rows in (base, now)
        ]
        if min(map(len, groups)) < 12:
            short = True
            continue
        for key, floor in FLOORS.items():
            if groups[0][0].get(key) is None:
                continue
            a, b = [np.array([r[key] for r in g], dtype=float) for g in groups]
            change = float(b.mean() - a.mean())
            binary = key in ("passed", "refusal", "polite")
            if binary:
                table = [[int(x.sum()), int(len(x) - x.sum())] for x in (a, b)]
                p = 1.0 if change == 0 else float(fisher_exact(table).pvalue)
                js = float(jensenshannon(*table, base=2) ** 2)
            else:
                p = float(ks_2samp(a, b, method="exact").pvalue)
                js = None
            tests.append(
                dict(
                    probe=pid,
                    category=groups[0][0]["category"],
                    metric=key,
                    baseline=float(a.mean()),
                    current=float(b.mean()),
                    effect=change,
                    p=p,
                    js=js,
                    material=abs(change) >= floor,
                )
            )
    if not tests:
        return {**result, "status": "INCONCLUSIVE"}
    rng = np.random.default_rng(47)
    for t, q in zip(tests, false_discovery_control([t["p"] for t in tests])):
        t["q"] = float(q)
        if q > 0.05 or not t["material"]:
            continue
        x, y = [
            np.array(
                [
                    r[t["metric"]]
                    for r in rows
                    if r["id"] == t["probe"] and "error" not in r
                ],
                dtype=float,
            )
            for rows in (base, now)
        ]
        diffs = rng.choice(y, (1000, len(y))).mean(1) - rng.choice(
            x, (1000, len(x))
        ).mean(1)
        pool = np.concatenate((x, y))
        perm = pool[np.argsort(rng.random((999, len(pool))), axis=1)]
        t["permutation_p"] = float(
            (
                1
                + (
                    np.abs(perm[:, len(x) :].mean(1) - perm[:, : len(x)].mean(1))
                    >= abs(t["effect"]) - 1e-10
                ).sum()
            )
            / 1000
        )
        t["ci"] = np.quantile(diffs, [0.025, 0.975]).tolist()
        result["signals"].append(t)
    result["status"] = (
        "CANDIDATE" if result["signals"] else "INCONCLUSIVE" if short else "HEALTHY"
    )
    return result


def classify(first: dict, second: dict) -> str:
    if second["status"] in ("CONFIG_CHANGED", "OPERATIONAL_DEGRADATION"):
        return second["status"]
    matches = [
        s["metric"]
        for s in first["signals"]
        for t in second["signals"]
        if (s["probe"], s["metric"]) == (t["probe"], t["metric"])
        and s["effect"] * t["effect"] > 0
    ]
    if not matches:
        return "INCONCLUSIVE"
    return "OPERATIONAL_DEGRADATION" if set(matches) == {"latency"} else "CONFIRMED"


def trend(history: list) -> str:
    if len(history) >= 4:
        fit = linregress(range(len(history)), history)
        if fit.pvalue < 0.05 and abs(fit.slope) > 0.01:
            return "gradual"
    return (
        "sudden"
        if len(history) > 1 and abs(history[-1] - history[-2]) > 0.08
        else "undetermined"
    )
