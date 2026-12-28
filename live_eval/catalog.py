"""Read-only discovery and fail-closed inference eligibility."""

import ipaddress
import os
import re
import time
from typing import Any
from urllib.parse import urlsplit

import httpx

KEYS = {
    "Gemini": ("GEMINI_API_KEY",),
    "Groq": ("GROQ_API_KEY",),
    "OpenRouter": ("OPENROUTER_API_KEY",),
    "Cerebras": ("CEREBRAS_API_KEY",),
    "Cloudflare": ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"),
    "Ollama": (),
}
CATALOGS = {
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
    "Groq": "https://api.groq.com/openai/v1/models",
    "OpenRouter": "https://openrouter.ai/api/v1/models",
    "Cerebras": "https://api.cerebras.ai/v1/models",
    "Cloudflare": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/models/search",
}
SAFE_MODEL = re.compile(r"@?[A-Za-z0-9_.:-]+(?:/[A-Za-z0-9_.:-]+)*")


class Blocked(RuntimeError):
    """A public-safe disposition. Never include transport payloads or secrets."""


def ollama_url() -> str:
    raw = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    parsed = urlsplit(raw)
    try:
        local = (
            parsed.hostname == "localhost"
            or ipaddress.ip_address(parsed.hostname or "").is_loopback
        )
    except ValueError:
        local = False
    if (
        not local
        or parsed.scheme not in {"http", "https"}
        or parsed.username
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise Blocked("Ollama requires a loopback origin for the zero-spend campaign")
    if parsed.hostname == "localhost":
        return f"{parsed.scheme}://127.0.0.1" + (
            f":{parsed.port}" if parsed.port else ""
        )
    return raw.rstrip("/")


def credentials(provider: str) -> dict[str, str]:
    missing = [name for name in KEYS[provider] if not os.getenv(name, "").strip()]
    if missing:
        raise Blocked("Missing " + ", ".join(missing))
    return {name: os.environ[name].strip() for name in KEYS[provider]}


def read_json(
    client: httpx.Client, address: str, headers: dict | None = None
) -> dict[str, Any]:
    try:
        res = client.get(address, headers=headers)
        if res.status_code != 200:
            raise Blocked(f"Catalog returned HTTP {res.status_code}")
        body = res.json()
        if not isinstance(body, dict):
            raise Blocked("Catalog response was not an object")
        return body
    except (httpx.RequestError, ValueError) as exc:
        raise Blocked(f"Catalog unavailable ({type(exc).__name__})") from None


def discover(client: httpx.Client, provider: str) -> list[dict]:
    env = credentials(provider)
    if provider == "Ollama":
        result = read_json(client, ollama_url() + "/api/tags")
        return [
            {
                "id": row["name"],
                "digest": row.get("digest"),
                "size": row.get("size", 0),
                "remote": bool(row.get("remote_model") or row.get("remote_host")),
            }
            for row in result.get("models", [])
        ]
    secret = env[KEYS[provider][0]]
    headers = (
        {"x-goog-api-key": secret}
        if provider == "Gemini"
        else {"Authorization": "Bearer " + secret}
    )
    url = CATALOGS[provider]
    if provider == "Cloudflare":
        account = env["CLOUDFLARE_ACCOUNT_ID"]
        if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
            raise Blocked("Cloudflare account identifier is invalid")
        url = url.format(account=account)
    result = read_json(client, url, headers)
    if provider == "Gemini":
        models = result.get("models", [])
        return [
            {
                "id": row["name"].removeprefix("models/"),
                "methods": row.get("supportedGenerationMethods", []),
            }
            for row in models
        ]
    if provider == "Cloudflare":
        return [
            {"id": row["name"], "task": (row.get("task") or {}).get("name")}
            for row in result.get("result", [])
        ]
    return [
        {
            "id": row["id"],
            "pricing": row.get("pricing"),
            "parameters": row.get("supported_parameters", []),
        }
        for row in result.get("data", [])
    ]


def zero_price(row: dict) -> bool:
    prices = row.get("pricing") or {}
    try:
        return all(float(prices[k]) == 0 for k in ("prompt", "completion")) and all(
            float(prices[k] or 0) == 0
            for k in ("request", "input_cache_read", "input_cache_write")
            if k in prices
        )
    except (KeyError, TypeError, ValueError):
        return False


def qualify(client: httpx.Client, entry: dict, now: float | None = None) -> dict:
    provider, model = entry["provider"], entry["model"]
    think = entry.get("ollama_think")
    if "ollama_think" in entry and (provider != "Ollama" or not isinstance(think, bool)):
        raise Blocked("ollama_think must be a boolean on an Ollama model")
    context = entry.get("ollama_num_ctx")
    if "ollama_num_ctx" in entry and (
        provider != "Ollama" or type(context) is not int or context < 512
    ):
        raise Blocked("ollama_num_ctx must be an Ollama context size of at least 512")
    if (
        not SAFE_MODEL.fullmatch(model)
        or ".." in model
        or model in {"openrouter/free", "openrouter/auto"}
    ):
        raise Blocked("Exact non-router model required")
    catalog = discover(client, provider)
    row = next((r for r in catalog if r["id"] == model), None)
    if row is None:
        raise Blocked("Requested model absent from the authenticated catalog")
    if provider == "Ollama" and (
        not row.get("digest")
        or not row.get("size")
        or row.get("remote")
        or model.endswith("-cloud")
        or model.endswith(":cloud")
    ):
        raise Blocked("An installed local model with a digest is required")
    if provider == "Gemini" and "generateContent" not in row["methods"]:
        raise Blocked("Model does not advertise generateContent")
    if provider == "Cloudflare" and row["task"] not in (
        "Text Generation",
        "Text Generation (LLM)",
    ):
        raise Blocked("Model does not advertise text generation")
    if provider != "Ollama":
        attestation = entry.get("account_verification") or {}
        checked = attestation.get("checked_at", 0)
        age = (time.time() if now is None else now) - checked
        if (
            not 0 <= age <= 86400
            or attestation.get("billing_disabled") is not True
            or attestation.get("eligible_model") != model
            or not attestation.get("evidence")
        ):
            raise Blocked(
                "Recent model-specific evidence of an enforced no-overage account is required"
            )
        if not {"temperature", "output_limit"} <= set(
            attestation.get("verified_controls", [])
        ):
            raise Blocked(
                "Record verified temperature and output-limit support before inference"
            )
        if provider == "Cerebras" and not (
            isinstance(attestation.get("nonbillable_credit_balance"), (int, float))
            and attestation["nonbillable_credit_balance"] > 0
        ):
            raise Blocked("Verify a positive nonbillable Cerebras trial-credit balance")
    if provider == "OpenRouter":
        route = entry.get("route")
        if not model.endswith(":free") or not zero_price(row) or not route:
            raise Blocked(
                "OpenRouter requires an exact zero-price free variant and a pinned provider"
            )
        endpoints = (
            read_json(client, CATALOGS[provider] + "/" + model + "/endpoints")
            .get("data", {})
            .get("endpoints", [])
        )
        route_row = next(
            (
                r
                for r in endpoints
                if route in (r.get("tag"), r.get("provider_name"))
                and zero_price(r)
                and {"max_tokens", "temperature"}
                <= set(r.get("supported_parameters", []))
            ),
            None,
        )
        if route_row is None:
            raise Blocked(
                "Pinned OpenRouter route lacks verified zero pricing or requested controls"
            )
    return {
        "provider": provider,
        "model": model,
        "catalog_verified": True,
        "route": entry.get("route"),
        "digest": row.get("digest"),
        "verified_at": now if now is not None else time.time(),
        **({"ollama_think": think} if think is not None else {}),
        **({"ollama_num_ctx": context} if context is not None else {}),
    }
