"""Run with python -m live_eval. All arguments and stdout are safe to publish."""

import argparse
import json
from math import ceil
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from scipy.stats import norm

from live_eval.catalog import KEYS, Blocked, credentials, discover, qualify
from live_eval.ledger import Ledger
from live_eval.report import export
from live_eval.runner import campaign, planned_baseline, subset
from live_eval.transport import MODES, Dispatch
from probes import standard


def status():
    info = {}
    for provider in KEYS:
        try:
            credentials(provider)
            info[provider] = (
                "configured" if KEYS[provider] else "local_endpoint_unchecked"
            )
        except Blocked as exc:
            info[provider] = str(exc)
    return info


def config(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data["matrix"]:
        if entry["provider"] not in KEYS:
            raise ValueError("Unknown provider")
        limits = entry["limits"]
        if any(
            type(limits[k]) is not int or limits[k] <= 0
            for k in ("rpm", "tpm", "rpd", "tpd")
        ):
            raise ValueError("All four provider limits must be positive integers")
        if entry["provider"] == "OpenRouter" and (
            limits["rpm"] > 20 or limits["rpd"] > 50
        ):
            raise ValueError("Default no-purchase OpenRouter cap is 20 RPM and 50 RPD")
    return data


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["status", "plan", "catalog", "verify", "probe", "run"]
    )
    parser.add_argument("--config", type=Path, default=Path("config/live-matrix.json"))
    parser.add_argument("--provider", choices=KEYS)
    parser.add_argument("--model")
    parser.add_argument(
        "--profile", choices=["fixed", "sensitivity", "adaptive"], default="fixed"
    )
    parser.add_argument(
        "--split", choices=["calibration", "validation", "test"], default="calibration"
    )
    parser.add_argument("--project", default="default")
    parser.add_argument("--ledger", default=".live-eval/quota.db")
    parser.add_argument("--output", type=Path, default=Path(".live-eval/results"))
    parser.add_argument("--interval", type=float, default=0.0)
    args = parser.parse_args()
    if args.command == "status":
        print(json.dumps(status(), indent=2))
        return
    document = config(args.config)
    matches = [
        entry
        for entry in document["matrix"]
        if (args.provider is None or entry["provider"] == args.provider)
        and (args.model is None or entry["model"] == args.model)
    ]
    if not matches:
        parser.error("No configured provider/model matched")
    if args.command in ("probe", "run") and len(matches) != 1:
        parser.error("Select one exact --provider and --model")
    if args.interval < 0:
        parser.error("Interval must be nonnegative")
    recipe = document.get("splits", {}).get(args.split, [])
    if not 1 <= len(recipe) <= 20 or any(
        r.get("scenario") not in MODES
        or not 0 <= r.get("magnitude", -1) <= 1
        or r.get("kind", "monitor") != "monitor"
        for r in recipe
    ):
        parser.error("Declare one to twenty valid monitoring steps for the split")
    report: list[dict[str, Any]] = []
    with httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client:
        for entry in matches:
            provider, model = entry["provider"], entry["model"]
            public = {"provider": provider, "model": model}
            try:
                baseline = planned_baseline(
                    subset(document["categories"], document["probes_per_family"]),
                    args.profile,
                )
                if args.command == "plan":
                    report.append(
                        {
                            **public,
                            "baseline_calls": len(baseline),
                            "power_assumption": {
                                "alpha_per_test": 0.05
                                / (20 * max(1, len(document["categories"]) * 2)),
                                "power": 0.90,
                                "block_sd": 0.12,
                                "effect": 0.14,
                                "approx_blocks_per_arm": ceil(
                                    2
                                    * (0.12 / 0.14) ** 2
                                    * (
                                        norm.isf(
                                            0.05
                                            / (
                                                40
                                                * max(
                                                    1, len(document["categories"]) * 2
                                                )
                                            )
                                        )
                                        + norm.ppf(0.90)
                                    )
                                    ** 2
                                ),
                            },
                            "baseline_reserved_tokens": sum(baseline),
                            "profile": args.profile,
                            "limits": entry["limits"],
                            "within_daily_caps": len(baseline) <= entry["limits"]["rpd"]
                            and sum(baseline) <= entry["limits"]["tpd"],
                        }
                    )
                    continue
                if args.command == "catalog":
                    rows = discover(client, provider)
                    report.append(
                        {
                            **public,
                            "listed": any(r["id"] == model for r in rows),
                            "catalog": rows,
                        }
                    )
                    continue
                verified = qualify(client, entry)
                if args.command == "verify":
                    report.append(verified)
                    continue
                ledger = Ledger(args.ledger)
                if args.command == "probe":
                    dispatch = Dispatch(
                        ledger, entry, "stable", 0.0, "connection-check"
                    )
                    rows = dispatch(
                        {"provider": provider, "model": model, "price": 0},
                        [standard()[0]],
                        "connection-check",
                        None,
                    )
                    report.append(
                        {
                            **verified,
                            "observation": rows[0],
                            "quota": ledger.summary(provider),
                        }
                    )
                    continue
                substitute = None
                if any(r["scenario"] == "substitution" for r in recipe):
                    substitute = entry.get("substitute")
                    second = next(
                        (
                            r
                            for r in document["matrix"]
                            if r["provider"] == provider
                            and r["model"] == substitute
                            and r.get("route") == entry.get("route")
                        ),
                        None,
                    )
                    if second is None:
                        raise Blocked(
                            "Declare a separately eligible exact substitution model on the same route"
                        )
                    qualify(client, second)
                result = campaign(
                    entry,
                    verified,
                    ledger,
                    profile=args.profile,
                    split=args.split,
                    project=args.project,
                    recipe=recipe,
                    categories=document["categories"],
                    probes_per_family=document["probes_per_family"],
                    interval=args.interval,
                    substitute=substitute,
                )
                filename = f"{provider.lower()}-{model.replace('/', '_').replace(':', '_')}-{args.profile}-{args.split}.json"
                path = args.output / filename
                export(
                    path,
                    {k: v for k, v in result.items() if k != "results"},
                    result["results"],
                )
                report.append(
                    {
                        **verified,
                        "state": result["state"],
                        "result_file": str(path),
                        "completed_steps": len(result["results"]),
                    }
                )
            except Blocked as exc:
                report.append({**public, "state": "blocked", "detail": str(exc)})
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
