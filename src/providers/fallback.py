"""Proveedor compuesto con conmutación automática a un proveedor de respaldo."""

from typing import Callable, Optional, Type, TypeVar

from pydantic import BaseModel

from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError

T = TypeVar("T", bound=BaseModel)


class FallbackProvider(LLMProvider):
    """Intenta con `primary` (ej. Gemini) y si falla conmuta a `secondary` (ej. Groq).

    Si se provee `preference_fn`, respeta la selección manual ("auto", "gemini", "groq").
    """

    def __init__(
        self,
        primary: LLMProvider,
        secondary: LLMProvider,
        preference_fn: Optional[Callable[[], str]] = None,
    ) -> None:
        self.primary = primary
        self.secondary = secondary
        self.preference_fn = preference_fn

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        image: Optional[str] = None,
    ) -> LLMResult[T]:
        pref = self.preference_fn() if self.preference_fn else "auto"
        call = {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "response_schema": response_schema,
            "temperature": temperature,
        }
        if image:
            call["image"] = image

        if pref == "gemini":
            return await self.primary.generate_structured(**call)
        if pref == "groq":
            return await self.secondary.generate_structured(**call)

        try:
            return await self.primary.generate_structured(**call)
        except LLMUpstreamError as primary_exc:
            try:
                result = await self.secondary.generate_structured(**call)
                result.used_fallback = True
                return result
            except LLMUpstreamError as secondary_exc:
                raise LLMUpstreamError(
                    f"Proveedor principal y respaldo fallaron: {primary_exc} | {secondary_exc}",
                    error_code=secondary_exc.error_code,
                ) from secondary_exc
