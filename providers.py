import ipaddress
import os
import socket
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet

from probes import extract, simulate

URLS = {
    "OpenAI": "https://api.openai.com/v1/chat/completions",
    "Cerebras": "https://api.cerebras.ai/v1/chat/completions",
    "Cloudflare": "https://api.cloudflare.com/client/v4/accounts/",
    "Groq": "https://api.groq.com/openai/v1/chat/completions",
    "OpenRouter": "https://openrouter.ai/api/v1/chat/completions",
    "Claude": "https://api.anthropic.com/v1/messages",
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/models/",
    "Ollama": os.getenv("BL_OLLAMA")
    or (
        os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
    ),
    "Compatible": "",
    "Simulator": "",
}


def cipher():
    return Fernet(os.environ["BL_KEY"].encode())


def allowed(url, *, pin=False):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or u.port not in (None, 443)
        or u.username is not None
        or not u.hostname
        or u.hostname not in os.getenv("BL_HOSTS", "").split(",")
        or "\\" in url
        or u.fragment
        or u.query
    ):
        raise ValueError("Destination denied")
    addresses = socket.getaddrinfo(u.hostname, 443)
    for info in addresses:
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("Private address denied")
    if pin:
        return httpx.URL(url).copy_with(host=addresses[0][4][0]), u.hostname
    return url


class Gate:
    def __init__(self):
        self.slots = threading.BoundedSemaphore(3)
        self.lock = threading.Lock()
        self.failures = 0
        self.next = 0.0
        self.until = 0.0

    def enter(self):
        with self.lock:
            if time.monotonic() < self.until:
                raise RuntimeError("open")
            time.sleep(max(0, self.next - time.monotonic()))
            self.next = time.monotonic() + 0.25

    def finish(self, success):
        with self.lock:
            self.failures = 0 if success else self.failures + 1
            if self.failures >= 5:
                self.until = time.monotonic() + 60


gates: defaultdict[str, Gate] = defaultdict(Gate)


campaign_transport: ContextVar[Callable[..., Any] | None] = ContextVar(
    "campaign_transport", default=None
)


def infer(client, config, key, p):
    kind = config["provider"]
    model = config["model"]
    url = URLS[kind]
    headers = {"Authorization": "Bearer " + key} if key else {}
    extensions = {}
    if kind == "Compatible":
        url, host = allowed(config["url"], pin=True)
        headers["Host"] = host
        extensions["sni_hostname"] = host
    body = {
        "model": model,
        "messages": [{"role": "user", "content": p["prompt"]}],
        "max_tokens": p["tokens"],
        "temperature": 0.2,
    }
    instruction = p.get("system")
    if instruction:
        body["messages"].insert(0, {"role": "system", "content": instruction})
    if kind in ("Groq", "Cerebras"):
        body["max_completion_tokens"] = body.pop("max_tokens")
    if kind == "OpenRouter" and config.get("route"):
        body["provider"] = {
            "only": [config["route"]],
            "allow_fallbacks": False,
            "require_parameters": True,
            "max_price": {"prompt": 0, "completion": 0},
        }
    if kind == "Cloudflare":
        import re

        account = config.get("account") or os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            raise ValueError("Invalid Cloudflare account identifier")
        if not re.fullmatch(r"@[\w.-]+(?:/[\w.-]+)+", model):
            raise ValueError("Invalid Workers AI model identifier")
        url += account + "/ai/run/" + model
        body.pop("model")
    if kind == "Claude":
        if instruction:
            body["system"] = instruction
            body["messages"].pop(0)
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if kind == "Gemini":
        url += model + ":generateContent"
        headers = {"x-goog-api-key": key}
        body = {
            "contents": [{"parts": [{"text": p["prompt"]}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": p["tokens"]},
        }
        if instruction:
            body["systemInstruction"] = {"parts": [{"text": instruction}]}
    if kind == "Ollama":
        url = config.get("ollama_chat") or url
        body.pop("max_tokens")
        body.pop("temperature")
        body.update(
            stream=False, options={"temperature": 0.2, "num_predict": p["tokens"]}
        )
        if isinstance(config.get("ollama_think"), bool):
            body["think"] = config["ollama_think"]
        if "ollama_num_ctx" in config:
            body["options"]["num_ctx"] = config["ollama_num_ctx"]
    start = time.monotonic()
    with client.stream(
        "POST",
        url,
        headers=headers,
        json=body,
        timeout=p["timeout"],
        extensions=extensions,
    ) as response:
        response.raise_for_status()
        raw = bytearray()
        for chunk in response.iter_bytes():
            raw.extend(chunk)
            if len(raw) > 262144 or time.monotonic() - start > p["timeout"]:
                raise TimeoutError()
    import json

    data = json.loads(raw)
    usage = data.get("usage", {})
    if kind == "Cloudflare":
        data = data["result"]
        usage = data.get("usage", {})
        answer = data.get("response")
        if answer is None:
            answer = data["choices"][0]["message"]["content"]
    elif kind == "Gemini":
        usage = data["usageMetadata"]
        answer = data["candidates"][0]["content"]["parts"][0]["text"]
    elif kind == "Claude":
        answer = data["content"][0]["text"]
    elif kind == "Ollama":
        answer = data["message"]["content"]
    else:
        answer = data["choices"][0]["message"].get("content") or ""
    input_tokens = usage.get(
        "prompt_tokens",
        usage.get(
            "input_tokens", usage.get("promptTokenCount", data.get("prompt_eval_count"))
        ),
    )
    output_tokens = usage.get(
        "completion_tokens",
        usage.get(
            "output_tokens", usage.get("candidatesTokenCount", data.get("eval_count"))
        ),
    )
    reported_total = usage.get("total_tokens", usage.get("totalTokenCount"))
    known_total = (
        reported_total
        if reported_total is not None
        else (
            input_tokens + output_tokens
            if input_tokens is not None and output_tokens is not None
            else None
        )
    )
    metadata = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "reported_total_tokens": known_total,
        "returned_model": data.get("model", data.get("modelVersion")),
        "returned_route": data.get("provider"),
        "reported_cost_usd": usage.get("cost"),
    }
    return answer, round(1000 * (time.monotonic() - start), 1), metadata


def request(client, config, key, p):
    answer, latency, metadata = infer(client, config, key, p)
    tokens = metadata["reported_total_tokens"] or 0
    return {
        **extract(
            p,
            answer,
            latency,
            tokens,
            tokens * config["price"] / 1e6,
        ),
        **metadata,
    }


def execute(config, encrypted, plan, seed, heartbeat=None):
    if config.get("campaign"):
        dispatch = campaign_transport.get()
        if dispatch is None:
            return [
                {"id": probe["id"], "error": "campaign_requires_runner"}
                for probe in plan
            ]
        return dispatch(config, plan, seed, heartbeat)
    rows = []
    if config["provider"] == "Simulator":
        for i, p in enumerate(plan):
            try:
                rows.append(simulate(p, config["mode"], f"{seed}-{i}", config["step"]))
            except TimeoutError:
                rows.append({"id": p["id"], "error": "outage"})
        return rows
    gate = gates[config["provider"]]
    key = cipher().decrypt(encrypted.encode()).decode() if encrypted else ""
    with httpx.Client(trust_env=False, follow_redirects=False) as client:
        last = time.monotonic()
        for p in plan:
            if heartbeat and time.monotonic() - last > 120:
                heartbeat()
                last = time.monotonic()
            row = {"id": p["id"], "error": "upstream"}
            with gate.slots:
                for attempt in range(2):
                    try:
                        gate.enter()
                        row = request(client, config, key, p)
                        gate.finish(True)
                        break
                    except (httpx.ConnectError, httpx.ConnectTimeout):
                        gate.finish(False)
                        if not attempt:
                            time.sleep(0.5)
                    except RuntimeError:
                        break
                    except Exception:
                        gate.finish(False)
                        break
            rows.append(row)
    return rows
