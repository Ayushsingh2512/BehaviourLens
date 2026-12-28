import json
import time

import httpx
import pytest
from sqlalchemy import create_engine

from db import Base, Session
from live_eval.catalog import Blocked, qualify, zero_price
from live_eval.ledger import Ledger
from live_eval.runner import campaign
from live_eval.transport import Dispatch
from probes import standard
from providers import request


def test_paid_or_unverified_remote_fails_closed(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    seen = []

    def lookup(req):
        seen.append(req.method)
        return httpx.Response(200, json={"data": [{"id": "openai/gpt-oss-20b"}]})

    with httpx.Client(transport=httpx.MockTransport(lookup)) as client:
        with pytest.raises(Blocked, match="no-overage"):
            qualify(client, {"provider": "Groq", "model": "openai/gpt-oss-20b"})
        with pytest.raises(Blocked, match="non-router"):
            qualify(client, {"provider": "OpenRouter", "model": "openrouter/free"})
    assert seen == ["GET"]
    assert not zero_price({"pricing": {"prompt": "0", "completion": "0.01"}})


def test_openrouter_qualifies_exact_free_route_without_base_variant(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "local-test-key")
    model = "liquid/lfm-3-1.7b:free"
    pricing = {"prompt": "0", "completion": "0", "request": "0"}
    requests = []

    def catalog(req):
        requests.append(req.url.path)
        if req.url.path == "/api/v1/models":
            return httpx.Response(
                200, json={"data": [{"id": model, "pricing": pricing}]}
            )
        return httpx.Response(
            200,
            json={
                "data": {
                    "endpoints": [
                        {
                            "tag": "liquid",
                            "pricing": pricing,
                            "supported_parameters": ["max_tokens", "temperature"],
                        }
                    ]
                }
            },
        )

    entry = {"provider": "OpenRouter", "model": model, "route": "liquid"}
    entry["account_verification"] = {
        "checked_at": 1000,
        "eligible_model": model,
        "billing_disabled": True,
        "evidence": "test-only account attestation",
        "verified_controls": ["temperature", "output_limit"],
    }
    with httpx.Client(transport=httpx.MockTransport(catalog)) as client:
        assert qualify(client, entry, now=1000)["route"] == "liquid"
    assert requests == ["/api/v1/models", f"/api/v1/models/{model}/endpoints"]


def test_provider_budget_survives_restart(tmp_path):
    path = str(tmp_path / "quota.db")
    a = Ledger(path)
    limits = {"rpm": 2, "tpm": 20, "rpd": 5, "tpd": 50}
    token = a.reserve("Groq", "initial", 10, limits, now=time.time())
    Ledger(path).reserve("Groq", "initial", 10, limits)
    with pytest.raises(Blocked, match="budget"):
        Ledger(path).reserve("Groq", "initial", 1, limits)
    a.outcome(token, "Groq", "429", tokens=45, retry_after=60)
    assert not Ledger(path).daily_room("Groq", limits, [1])
    with pytest.raises(Blocked, match="cooldown"):
        Ledger(path).reserve("Groq", "initial", 1, limits)


def test_ollama_answer_only_is_opt_in():
    sent = []

    def handler(req):
        sent.append(json.loads(req.content))
        return httpx.Response(
            200, json={"message": {"content": "LEMON"}, "eval_count": 2}
        )

    config = {"provider": "Ollama", "model": "qwen3:1.7b", "price": 0}
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        request(client, config, "", standard()[0])
        answer = request(
            client,
            {**config, "ollama_think": False, "ollama_num_ctx": 1024},
            "",
            standard()[0],
        )
    assert "think" not in sent[0]
    assert "num_ctx" not in sent[0]["options"]
    assert sent[1]["think"] is False
    assert sent[1]["options"]["num_ctx"] == 1024
    assert answer["passed"] == 1


def test_punctuation_intervention_changes_measured_reply_only(tmp_path, monkeypatch):
    probes = standard()[:2]
    seen = []

    def inference(client, config, key, probe):
        seen.append((config["model"], probe.copy()))
        return probe["expected"], 5.0, {"reported_total_tokens": 7}

    monkeypatch.setattr("live_eval.transport.infer", inference)
    monkeypatch.setattr("live_eval.transport.time.sleep", lambda _: None)
    entry = {
        "provider": "Ollama",
        "model": "qwen3:1.7b",
        "limits": {"rpm": 120, "tpm": 160000, "rpd": 100, "tpd": 100000},
    }
    ledger = Ledger(str(tmp_path / "quota.db"))
    request_config = {"model": entry["model"]}
    stable = Dispatch(ledger, entry, "stable", 0, "audit")(
        request_config, probes, "a", None
    )
    treated = Dispatch(ledger, entry, "punctuation", 1, "audit")(
        request_config, probes, "b", None
    )
    assert [r["passed"] for r in stable] == [1, 1]
    assert [r["passed"] for r in treated] == [0, 1]
    assert seen[:2] == seen[2:]
    assert all("scenario" not in r for r in treated)


@pytest.mark.parametrize("provider", ["Cerebras", "Cloudflare"])
def test_new_adapters_parse_usage(provider):
    p = standard()[0]
    body = {
        "choices": [{"message": {"content": p["expected"]}}],
        "usage": {"prompt_tokens": 15, "completion_tokens": 2},
    }

    def handler(req):
        assert req.headers["Authorization"] == "Bearer sample"
        if provider == "Cloudflare":
            assert "/ai/run/@cf/" in str(req.url)
            return httpx.Response(200, json={"result": body})
        assert req.url.host == "api.cerebras.ai"
        return httpx.Response(200, json=body)

    model = "@cf/meta/example" if provider == "Cloudflare" else "gpt-oss-120b"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r = request(
            client,
            {"provider": provider, "model": model, "price": 0, "account": "a" * 32},
            "sample",
            p,
        )
    assert (r["passed"], r["input_tokens"], r["output_tokens"], r["tokens"]) == (
        1,
        15,
        2,
        17,
    )


def test_live_campaign_uses_graph_and_resumes_without_replay(tmp_path, monkeypatch):
    import workflow

    monkeypatch.setattr(workflow, "url", "sqlite:///unused")
    monkeypatch.setenv("BL_CHECKPOINT", str(tmp_path / "graph.db"))
    engine = create_engine("sqlite:///" + str(tmp_path / "campaign.db"))
    Base.metadata.create_all(engine)
    original = Session.kw["bind"]
    Session.configure(bind=engine)
    calls = []

    def inference(client, config, key, probe):
        calls.append(probe["id"])
        return (
            probe["expected"],
            12.0,
            {
                "input_tokens": 4,
                "output_tokens": 2,
                "reported_total_tokens": 6,
                "returned_model": config["model"],
                "reported_cost_usd": None,
            },
        )

    monkeypatch.setattr("live_eval.transport.infer", inference)
    monkeypatch.setattr("live_eval.transport.time.sleep", lambda _: None)
    entry = {
        "provider": "Ollama",
        "model": "gemma3:1b",
        "limits": {"rpm": 99999, "tpm": 9999999, "rpd": 300, "tpd": 1000000},
    }
    args = dict(
        profile="fixed",
        split="test",
        project="lab",
        recipe=[
            {"scenario": "json", "magnitude": 1.0},
            {"scenario": "configuration", "magnitude": 0.0},
        ],
        categories=["JSON"],
        probes_per_family=1,
        interval=0,
    )
    ledger = Ledger(str(tmp_path / "quota.db"))
    try:
        result = campaign(
            entry, {"provider": "Ollama", "model": "gemma3:1b"}, ledger, **args
        )
        assert result["state"] == "complete"
        assert [r["classification"] for r in result["results"]] == [
            "HEALTHY",
            "CONFIRMED",
            "CONFIG_CHANGED",
        ]
        assert result["results"][1]["panels"]["confirmation"]["observed"] == 20
        assert sum(r["attempts"] for r in result["results"]) == 80 == len(calls)
        assert (
            campaign(
                entry, {"provider": "Ollama", "model": "gemma3:1b"}, ledger, **args
            )["state"]
            == "complete"
        )
        assert len(calls) == 80
    finally:
        Session.configure(bind=original)
        engine.dispose()
