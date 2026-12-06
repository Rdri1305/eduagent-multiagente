"""Dependencias compartidas de FastAPI (inyección del puerto LLMProvider)."""

from functools import lru_cache
from typing import Optional, Type

from src.config import get_settings
from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError, T
from src.providers.fallback import FallbackProvider
from src.providers.gemini import GeminiProvider
from src.providers.groq import GroqProvider
from src.providers.quota import get_quota_tracker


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
        image: Optional[str] = None,
    ) -> LLMResult[T]:
        raise LLMUpstreamError(
            "No hay API key configurada (GEMINI_API_KEY o GROQ_API_KEY) en el archivo .env.",
            error_code="PROVIDER_NOT_CONFIGURED",
        )


@lru_cache
def get_llm_provider() -> LLMProvider:
    """Instancia única del proveedor IA (Gemini con respaldo automático a Groq si hay clave).

    Es única para que el semáforo MAX_CONCURRENT_LLM se comparta entre todas las
    solicitudes. En las pruebas se reemplaza con `app.dependency_overrides`.
    """
    settings = get_settings()
    has_gemini = bool(
        settings.gemini_api_key and settings.gemini_api_key != "tu_api_key_aqui"
    )
    has_groq = bool(
        settings.groq_api_key and settings.groq_api_key != "tu_groq_api_key_aqui"
    )

    if has_gemini and has_groq:
        return FallbackProvider(
            GeminiProvider(settings),
            GroqProvider(settings),
            preference_fn=get_quota_tracker().get_preference,
        )
    if has_gemini:
        return GeminiProvider(settings)
    if has_groq:
        return GroqProvider(settings)
    return UnconfiguredProvider()
