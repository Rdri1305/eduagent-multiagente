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
