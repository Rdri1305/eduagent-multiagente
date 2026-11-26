"""Puerto hexagonal LLMProvider y adaptadores intercambiables (Gemini / Ollama)."""

from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError
from src.providers.gemini import GeminiProvider

__all__ = ["LLMProvider", "LLMResult", "LLMUpstreamError", "GeminiProvider"]
