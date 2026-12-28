import csv
import json
import sys
from pathlib import Path

import httpx
import pytest

from live_eval import __main__ as cli
from live_eval.report import export


@pytest.fixture
def recipe(tmp_path):
    path = tmp_path / "local.json"
    path.write_text(
        Path("config/qwen3-laptop-smoke.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return path


def test_cli_plans_independent_panels_and_profiles(recipe, monkeypatch, capsys):
    def plan(profile):
        monkeypatch.setattr(
            sys,
            "argv",
            ["live_eval", "plan", "--config", str(recipe), "--profile", profile],
        )
        cli.main()
        return json.loads(capsys.readouterr().out)[0]

    fixed, sensitive, adaptive = (
        plan(profile) for profile in ("fixed", "sensitivity", "adaptive")
    )
    assert fixed["baseline_calls"] == adaptive["baseline_calls"] == 40
    assert sensitive["baseline_calls"] == 160
    assert (
        sensitive["baseline_reserved_tokens"] == 4 * fixed["baseline_reserved_tokens"]
    )
    assert fixed["power_assumption"]["approx_blocks_per_arm"] > 10


def test_cli_catalog_and_verify_report_only_installed_model(
    recipe, monkeypatch, capsys
):
    seen = []
    client_type = httpx.Client

    def transport(req):
        seen.append((req.method, req.url.path))
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "qwen3:1.7b", "digest": "local-model-digest", "size": 500},
                ]
            },
        )

    monkeypatch.setattr(
        cli.httpx,
        "Client",
        lambda **kwargs: client_type(
            transport=httpx.MockTransport(transport), **kwargs
        ),
    )
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    for command in ("catalog", "verify"):
        monkeypatch.setattr(
            sys, "argv", ["live_eval", command, "--config", str(recipe)]
        )
        cli.main()
        row = json.loads(capsys.readouterr().out)[0]
        if command == "catalog":
            assert row["listed"] and row["catalog"][0]["digest"] == "local-model-digest"
        else:
            assert row["catalog_verified"] and row["ollama_think"] is False
    assert seen == [("GET", "/api/tags")] * 2


def test_export_excludes_retries_and_keeps_unknown_cost(tmp_path):
    path = tmp_path / "report.json"
    common = dict(
        kind="monitor",
        profile="fixed",
        magnitude=0.2,
        classification="CONFIRMED",
        scenario="punctuation",
        elapsed_seconds=5,
        attempts=12,
        input_tokens=100,
        output_tokens=12,
        reported_cost_usd=None,
        behavioral_positive=True,
        evidence={"tests": [{"q": 0.001, "metric": "behavior", "material": True}]},
    )
    rows = [
        dict(common, id="found"),
        dict(common, id="uncertain", classification="INCONCLUSIVE"),
        dict(common, id="retry", classification="RETRY"),
        dict(common, id="anchor", kind="baseline", classification="HEALTHY"),
    ]
    export(
        path,
        {
            "provider": "Ollama",
            "model": "qwen3:1.7b",
            "attempt_history": [{"status": "paused"}],
        },
        rows,
    )
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["metrics"]["confusion"] == {"tp": 1, "fp": 0, "fn": 1, "tn": 0}
    assert report["metrics"]["calls_per_detection"] == 24
    assert report["metrics"]["reported_cost_usd"] is None
    assert report["incomplete_attempts"] == [{"status": "paused"}]
    with path.with_suffix(".pr.csv").open(encoding="utf-8") as stream:
        assert list(csv.DictReader(stream))[0]["positive"] == "2"
    assert len(
        path.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()
    ) == len(rows)
