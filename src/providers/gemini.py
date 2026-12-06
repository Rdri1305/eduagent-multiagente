"""Adaptador Google Gemini con concurrencia, timeout, fallback 429 y Self-Healing."""

import asyncio
import base64
import time
from typing import Any, Optional, Type, TypeVar
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from src.config import Settings, get_settings
from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError
from src.providers.quota import get_quota_tracker

T = TypeVar("T", bound=BaseModel)


def _is_rate_limit_or_transient(exc: Exception) -> bool:
    """Detecta errores HTTP 429 o fallos transitorios de red/servicio."""
    msg = str(exc).lower()
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if status_code in (429, 500, 502, 503, 504):
        return True
    return any(tok in msg for tok in ("429", "resource_exhausted", "rate limit", "quota", "unavailable"))


class GeminiProvider(LLMProvider):
    """Implementación de LLMProvider usando google-genai SDK."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[Any] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client or genai.Client(api_key=self.settings.gemini_api_key)
        self.semaphore = asyncio.Semaphore(self.settings.max_concurrent_llm)

    def _call_sync(
        self,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float,
        image: Optional[str] = None,
    ) -> Any:
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=response_schema,
        )
        contents: Any = user_prompt
        if image:
            header, encoded = image.split(",", 1)
            mime_type = header.removeprefix("data:").removesuffix(";base64")
            part = types.Part.from_bytes(data=base64.b64decode(encoded), mime_type=mime_type)
            contents = [part, user_prompt]
        return self.client.models.generate_content(
            model=model_name,
            contents=contents,
            config=config,
        )

    async def _invoke_with_resilience(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float,
        image: Optional[str] = None,
    ) -> tuple[Any, str, bool]:
        """Ejecuta llamada con semáforo, timeout, backoff y fallback a Flash-Lite."""
        primary = self.settings.primary_model
        fallback = self.settings.fallback_model
        timeout = self.settings.llm_timeout_seconds

        last_exc: Optional[Exception] = None
        # Máximo 2 reintentos sobre el modelo principal con backoff exponencial (0.5s, 1.0s)
        for attempt in range(3):
            try:
                async with self.semaphore:
                    resp = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._call_sync,
                            primary,
                            system_prompt,
                            user_prompt,
                            response_schema,
                            temperature,
                            image,
                        ),
                        timeout=timeout,
                    )
                return resp, primary, False
            except Exception as exc:
                last_exc = exc
                is_429 = _is_rate_limit_or_transient(exc)
                get_quota_tracker().record_error("gemini", str(exc), is_429=is_429)
                if not isinstance(exc, asyncio.TimeoutError) and not is_429:
                    raise LLMUpstreamError(f"Error no recuperable en Gemini: {exc}") from exc
                if attempt < 2:
                    await asyncio.sleep(0.5 * (2**attempt))

        # Conmutación automática al modelo de respaldo (gemini-2.5-flash-lite)
        try:
            async with self.semaphore:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._call_sync,
                        fallback,
                        system_prompt,
                        user_prompt,
                        response_schema,
                        temperature,
                        image,
                    ),
                    timeout=timeout,
                )
            return resp, fallback, True
        except Exception as exc:
            raise LLMUpstreamError(
                f"Fallo en modelo principal ({primary}) y respaldo ({fallback}): {last_exc} / {exc}"
            ) from exc

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        image: Optional[str] = None,
    ) -> LLMResult[T]:
        """Genera salida estructurada con validación Pydantic y Self-Healing (RN-04)."""
        start = time.perf_counter()
        current_prompt = user_prompt
        format_retries = 0
        used_fallback = False
        model_used = self.settings.primary_model
        last_validation_error: Optional[Exception] = None

        for retry in range(self.settings.max_format_retries + 1):
            resp, model_used, step_fallback = await self._invoke_with_resilience(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                response_schema=response_schema,
                temperature=temperature,
                image=image,
            )
            used_fallback = used_fallback or step_fallback

            raw_text = getattr(resp, "text", None) or ""
            try:
                parsed = response_schema.model_validate_json(raw_text)
                get_quota_tracker().record_success("gemini", model_used)
                latency_ms = int((time.perf_counter() - start) * 1000)
                usage = getattr(resp, "usage_metadata", None)
                return LLMResult(
                    parsed=parsed,
                    model_used=model_used,
                    latency_ms=latency_ms,
                    tokens_in=getattr(usage, "prompt_token_count", None),
                    tokens_out=getattr(usage, "candidates_token_count", None),
                    used_fallback=used_fallback,
                    format_retries=format_retries,
                )
            except ValidationError as exc:
                last_validation_error = exc
                if retry < self.settings.max_format_retries:
                    format_retries += 1
                    current_prompt = (
                        f"{user_prompt}\n\n"
                        f"[CORRECCIÓN DE FORMATO REQUERIDA - RN-04]\n"
                        f"Tu respuesta anterior no cumplió el esquema JSON obligatorio:\n{exc}\n"
                        f"Corrige únicamente el formato y responde en JSON válido."
                    )

        raise LLMUpstreamError(
            f"Salida inválida tras {self.settings.max_format_retries} reintentos de formato: {last_validation_error}",
            error_code="ERROR_SCHEMA",
        )
