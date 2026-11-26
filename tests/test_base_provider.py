"""Pruebas unitarias de GeminiProvider (fallback 429 y Self-Healing RN-04)."""

from types import SimpleNamespace
import pytest
from pydantic import BaseModel

from src.config import Settings
from src.providers.gemini import GeminiProvider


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
    settings = Settings(gemini_api_key="test-key")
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
    settings = Settings(gemini_api_key="test-key")
    provider = GeminiProvider(settings=settings, client=fake_client)

    res = await provider.generate_structured("sys", "usr", _DummyOut)
    assert res.parsed.answer == 7
    assert res.format_retries == 1
    assert res.used_fallback is False
