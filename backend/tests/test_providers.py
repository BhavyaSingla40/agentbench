import asyncio
import httpx
import pytest

from app.providers import GeminiProvider, ProviderError

CONFIG = dict(model="test-model", temperature=0, max_tokens=128, system_prompt="")


@pytest.mark.parametrize(
    "codes,expected",
    [([429, 200], True), ([503, 200], True), ([401], False), ([503, 503, 503], False)],
)
def test_provider_retry(monkeypatch, codes, expected):
    attempts = []

    def respond(request):
        code = codes[len(attempts)]
        attempts.append(code)
        return httpx.Response(
            code,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": '{"tool":"submit","arguments":{"answer":3}}'}
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 3},
            },
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    if expected:
        result, usage = asyncio.run(GeminiProvider().act(CONFIG, {}, 42))
        assert result["arguments"]["answer"] == 3 and usage["input_tokens"] == 5
    else:
        with pytest.raises(ProviderError):
            asyncio.run(GeminiProvider().act(CONFIG, {}, 42))
    assert attempts == codes


def test_malformed_gemini(monkeypatch):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: original(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json={"candidates": []})
            )
        ),
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    with pytest.raises(ProviderError, match="Malformed"):
        asyncio.run(GeminiProvider().act(CONFIG, {}, 0))
