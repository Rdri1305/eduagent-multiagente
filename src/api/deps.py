"""Dependencias compartidas de FastAPI (inyección del puerto LLMProvider)."""

from functools import lru_cache

from src.providers.base import LLMProvider
from src.providers.gemini import GeminiProvider


@lru_cache
def get_llm_provider() -> LLMProvider:
    """Instancia única de GeminiProvider.

    Es única para que el semáforo MAX_CONCURRENT_LLM se comparta entre todas las
    solicitudes. En las pruebas se reemplaza con `app.dependency_overrides`.
    """
    return GeminiProvider()
