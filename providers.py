import ipaddress
import os
import socket
import threading
import time
from collections import defaultdict
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet

from probes import extract, simulate

URLS = {
    "OpenAI": "https://api.openai.com/v1/chat/completions",
    "Groq": "https://api.groq.com/openai/v1/chat/completions",
    "OpenRouter": "https://openrouter.ai/api/v1/chat/completions",
    "Claude": "https://api.anthropic.com/v1/messages",
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/models/",
    "Ollama": os.getenv("BL_OLLAMA", "http://127.0.0.1:11434/api/chat"),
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


def request(client, config, key, p):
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
    if kind == "Claude":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if kind == "Gemini":
        url += model + ":generateContent"
        headers = {"x-goog-api-key": key}
        body = {
            "contents": [{"parts": [{"text": p["prompt"]}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": p["tokens"]},
        }
    if kind == "Ollama":
        body.pop("max_tokens")
        body.pop("temperature")
        body.update(
            stream=False, options={"temperature": 0.2, "num_predict": p["tokens"]}
        )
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
    if kind == "Gemini":
        answer, tokens = (
            data["candidates"][0]["content"]["parts"][0]["text"],
            data["usageMetadata"]["totalTokenCount"],
        )
    elif kind == "Claude":
        answer, tokens = (
            data["content"][0]["text"],
            usage["input_tokens"] + usage["output_tokens"],
        )
    elif kind == "Ollama":
        answer, tokens = (
            data["message"]["content"],
            data["prompt_eval_count"] + data["eval_count"],
        )
    else:
        answer, tokens = data["choices"][0]["message"]["content"], usage["total_tokens"]
    return extract(
        p,
        answer,
        round(1000 * (time.monotonic() - start), 1),
        tokens,
        tokens * config["price"] / 1e6,
    )


def execute(config, encrypted, plan, seed, heartbeat=None):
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
