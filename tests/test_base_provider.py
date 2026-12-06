"""Pruebas unitarias de GeminiProvider (fallback 429 y Self-Healing RN-04)."""

from types import SimpleNamespace
import httpx
import pytest
from pydantic import BaseModel

from src.api import deps
from src.config import Settings
from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError
from src.providers.fallback import FallbackProvider
from src.providers.gemini import GeminiProvider
from src.providers.groq import GroqProvider


class _DummyOut(BaseModel):
    answer: int


class _FakeModels:
    def __init__(self, responses: list) -> None:
        self._responses = list(responses)
        self.calls: list[str] = []

    def generate_content(self, model: str, contents: str, config):
        self.calls.append(model)
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


@pytest.mark.asyncio
async def test_gemini_fallback_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fast_sleep(_):
        return None

    monkeypatch.setattr("asyncio.sleep", _fast_sleep)

    fake_models = _FakeModels(
        [
            RuntimeError("429 RESOURCE_EXHAUSTED"),
            RuntimeError("429 RESOURCE_EXHAUSTED"),
            RuntimeError("429 RESOURCE_EXHAUSTED"),
            SimpleNamespace(
                text='{"answer": 42}',
                usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5),
            ),
        ]
    )
    fake_client = SimpleNamespace(models=fake_models)
    settings = Settings(_env_file=None, gemini_api_key="test-key")
    provider = GeminiProvider(settings=settings, client=fake_client)

    res = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res.parsed.answer == 42
    assert res.used_fallback is True
    assert res.model_used == "gemini-2.5-flash-lite"
    assert fake_models.calls == [
        "gemini-2.5-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]


@pytest.mark.asyncio
async def test_gemini_self_healing_format_retry() -> None:
    fake_models = _FakeModels(
        [
            SimpleNamespace(text='{"wrong": "field"}', usage_metadata=None),
            SimpleNamespace(text='{"answer": 7}', usage_metadata=None),
        ]
    )
    fake_client = SimpleNamespace(models=fake_models)
    settings = Settings(_env_file=None, gemini_api_key="test-key")
    provider = GeminiProvider(settings=settings, client=fake_client)

    res = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res.parsed.answer == 7
    assert res.format_retries == 1
    assert res.used_fallback is False


@pytest.mark.asyncio
async def test_groq_fallback_on_429_and_self_healing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fast_sleep(_):
        return None

    monkeypatch.setattr("asyncio.sleep", _fast_sleep)

    models_called: list[str] = []
    responses = [
        httpx.Response(429, json={"error": "rate limit"}),
        httpx.Response(429, json={"error": "rate limit"}),
        httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"wrong": 1}'}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 4},
            },
        ),
        httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer": 99}'}}],
                "usage": {"prompt_tokens": 15, "completion_tokens": 6},
            },
        ),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content.decode("utf-8"))
        models_called.append(body["model"])
        return responses.pop(0)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = GroqProvider(
            settings=Settings(_env_file=None, groq_api_key="groq-test"), client=client
        )
        res = await provider.generate_structured("sys", "usr", _DummyOut)

    assert res.parsed.answer == 99
    assert res.used_fallback is True
    assert res.format_retries == 1
    assert res.model_used == "openai/gpt-oss-120b"
    assert models_called == [
        "openai/gpt-oss-120b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


@pytest.mark.parametrize(
    ("headers", "expected"),
    [({"retry-after": "3"}, 3.5), ({"retry-after": "120"}, 25.0), ({}, 0.5)],
)
def test_groq_waits_what_the_api_asks(headers, expected) -> None:
    from src.providers.groq import _retry_delay

    assert _retry_delay(httpx.Response(429, headers=headers)) == expected


@pytest.mark.asyncio
async def test_groq_retries_when_model_generates_invalid_json() -> None:
    responses = [
        httpx.Response(400, json={"error": {"code": "json_validate_failed"}}),
        httpx.Response(200, json={"choices": [{"message": {"content": '{"answer": 7}'}}]}),
    ]
    transport = httpx.MockTransport(lambda request: responses.pop(0))
    async with httpx.AsyncClient(transport=transport) as client:
        provider = GroqProvider(
            settings=Settings(_env_file=None, groq_api_key="groq-test"), client=client
        )
        res = await provider.generate_structured("sys", "usr", _DummyOut)

    assert res.parsed.answer == 7
    assert res.used_fallback is False


@pytest.mark.asyncio
async def test_fallback_provider_switches_to_secondary() -> None:
    class _FailingPrimary(LLMProvider):
        async def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
            raise LLMUpstreamError("429 quota exceeded")

    class _OkSecondary(LLMProvider):
        async def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
            return LLMResult(parsed=_DummyOut(answer=55), model_used="openai/gpt-oss-120b", latency_ms=25)

    provider = FallbackProvider(_FailingPrimary(), _OkSecondary())
    res = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res.parsed.answer == 55
    assert res.used_fallback is True
    assert res.model_used == "openai/gpt-oss-120b"


def test_deps_selects_fallback_or_groq_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    deps.get_llm_provider.cache_clear()
    monkeypatch.setattr(
        deps,
        "get_settings",
        lambda: Settings(_env_file=None, gemini_api_key="gem-key", groq_api_key="groq-key"),
    )
    assert isinstance(deps.get_llm_provider(), FallbackProvider)

    deps.get_llm_provider.cache_clear()
    monkeypatch.setattr(
        deps,
        "get_settings",
        lambda: Settings(_env_file=None, gemini_api_key="", groq_api_key="groq-key"),
    )
    assert isinstance(deps.get_llm_provider(), GroqProvider)
    deps.get_llm_provider.cache_clear()


@pytest.mark.asyncio
async def test_fallback_provider_respects_manual_preference() -> None:
    class _Primary(LLMProvider):
        async def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
            return LLMResult(parsed=_DummyOut(answer=1), model_used="gemini-2.5-flash", latency_ms=10)

    class _Secondary(LLMProvider):
        async def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
            return LLMResult(parsed=_DummyOut(answer=2), model_used="openai/gpt-oss-120b", latency_ms=10)

    pref = "groq"
    provider = FallbackProvider(_Primary(), _Secondary(), preference_fn=lambda: pref)
    res_groq = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res_groq.parsed.answer == 2

    pref = "gemini"
    res_gem = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res_gem.parsed.answer == 1


@pytest.mark.asyncio
async def test_groq_records_ratelimit_headers_in_quota_tracker() -> None:
    from src.providers.quota import get_quota_tracker

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "x-ratelimit-remaining-requests": "14399",
                "x-ratelimit-limit-requests": "14400",
                "x-ratelimit-remaining-tokens": "5900",
                "x-ratelimit-limit-tokens": "6000",
            },
            json={"choices": [{"message": {"content": '{"answer": 7}'}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = GroqProvider(
            settings=Settings(_env_file=None, groq_api_key="groq-test"), client=client
        )
        await provider.generate_structured("sys", "usr", _DummyOut)

    snap = get_quota_tracker().snapshot(Settings(_env_file=None, groq_api_key="groq-test"))
    assert snap["groq"]["remaining_requests"] == 14399
    assert snap["groq"]["limit_requests"] == 14400


def test_prompt_guard_classifier_blocks_malicious_and_allows_benign() -> None:
    from src.agents.guards import classify_prompt_injection_groq

    settings = Settings(_env_file=None, groq_api_key="groq-test")

    malicious_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": "JAILBREAK"}}]})
    )
    with httpx.Client(transport=malicious_transport) as client:
        ok, reason = classify_prompt_injection_groq("subtle bypass", settings=settings, client=client)
    assert ok is False
    assert reason and "INPUT_REJECTED_SECURITY" in reason

    benign_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": "BENIGN"}}]})
    )
    with httpx.Client(transport=benign_transport) as client:
        ok, reason = classify_prompt_injection_groq("def height(root): return 0", settings=settings, client=client)
    assert ok is True
    assert reason is None
