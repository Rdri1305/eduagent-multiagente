"""Dependencias compartidas de FastAPI (inyección del puerto LLMProvider)."""

from functools import lru_cache
from typing import Type

from src.config import get_settings
from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError, T
from src.providers.gemini import GeminiProvider


class UnconfiguredProvider(LLMProvider):
    """Proveedor usado cuando falta GEMINI_API_KEY.

    Falla de forma controlada (LLMUpstreamError -> HTTP 503) en lugar de romper
    la aplicación con un error 500 al construir el cliente de Gemini.
    """

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
    ) -> LLMResult[T]:
        raise LLMUpstreamError(
            "GEMINI_API_KEY no está configurada en el archivo .env.",
            error_code="PROVIDER_NOT_CONFIGURED",
        )


@lru_cache
def get_llm_provider() -> LLMProvider:
    """Instancia única del proveedor IA.

    Es única para que el semáforo MAX_CONCURRENT_LLM se comparta entre todas las
    solicitudes. En las pruebas se reemplaza con `app.dependency_overrides`.
    """
    settings = get_settings()
    if not settings.gemini_api_key or settings.gemini_api_key == "tu_api_key_aqui":
        return UnconfiguredProvider()
    return GeminiProvider(settings)
