"""Proveedor compuesto con conmutación automática a un proveedor de respaldo."""

from typing import Type, TypeVar

from pydantic import BaseModel

from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError

T = TypeVar("T", bound=BaseModel)


class FallbackProvider(LLMProvider):
    """Intenta con `primary` (ej. Gemini) y si falla conmuta a `secondary` (ej. Groq)."""

    def __init__(self, primary: LLMProvider, secondary: LLMProvider) -> None:
        self.primary = primary
        self.secondary = secondary

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
    ) -> LLMResult[T]:
        try:
            return await self.primary.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                temperature=temperature,
            )
        except LLMUpstreamError as primary_exc:
            try:
                result = await self.secondary.generate_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_schema=response_schema,
                    temperature=temperature,
                )
                result.used_fallback = True
                return result
            except LLMUpstreamError as secondary_exc:
                raise LLMUpstreamError(
                    f"Proveedor principal y respaldo fallaron: {primary_exc} | {secondary_exc}",
                    error_code=secondary_exc.error_code,
                ) from secondary_exc
