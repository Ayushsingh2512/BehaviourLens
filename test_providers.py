import httpx
import pytest

from probes import standard
from providers import allowed, request


@pytest.mark.parametrize(
    "provider",
    ["OpenAI", "Groq", "OpenRouter", "Claude", "Gemini", "Ollama", "Compatible"],
)
def test_protocols(provider, monkeypatch):
    p = standard()[0]
    a = p["expected"]
    monkeypatch.setenv("BL_HOSTS", "example.org")
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda *_: [(None, None, None, None, ("93.184.216.34", 443))],
    )

    def reply(req):
        assert req.method == "POST"
        return httpx.Response(
            200,
            json={
                "usage": {"input_tokens": 4, "output_tokens": 1, "total_tokens": 5},
                "choices": [{"message": {"content": a}}],
                "content": [{"text": a}],
                "candidates": [{"content": {"parts": [{"text": a}]}}],
                "usageMetadata": {"totalTokenCount": 5},
                "message": {"content": a},
                "prompt_eval_count": 4,
                "eval_count": 1,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(reply)) as c:
        row = request(
            c,
            dict(
                provider=provider, model="model", price=2, url="https://example.org/v1"
            ),
            "test",
            p,
        )
    assert row["tokens"] == 5 and row["passed"] == 1 and row["cost"] == 0.00001


def test_deny_internal(monkeypatch):
    monkeypatch.setenv("BL_HOSTS", "example.org")
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda *_: [(None, None, None, None, ("169.254.169.254", 443))],
    )
    with pytest.raises(ValueError):
        allowed("https://example.org")


def test_throttled_upstream_is_recorded_as_missing(monkeypatch):
    import httpx

    import providers

    probe = providers_probe()
    client_class = httpx.Client
    transport = httpx.MockTransport(lambda _: httpx.Response(429))
    monkeypatch.setattr(
        providers.httpx, "Client", lambda **_: client_class(transport=transport)
    )
    monkeypatch.setattr(providers, "gates", {"OpenAI": providers.Gate()})
    row = providers.execute(
        {"provider": "OpenAI", "model": "mock", "price": 0}, None, [probe], "seed"
    )
    assert row == [{"id": probe["id"], "error": "upstream"}]
    assert providers.gates["OpenAI"].failures == 1


def providers_probe():
    from probes import standard

    return standard()[0]
