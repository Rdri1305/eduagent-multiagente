"""Adaptador Groq (API compatible con OpenAI) con timeout, fallback y Self-Healing."""

import asyncio
import json
import time
from typing import Any, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from src.config import Settings, get_settings
from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError
from src.providers.quota import get_quota_tracker

T = TypeVar("T", bound=BaseModel)


def _is_retryable(response: httpx.Response) -> bool:
    """Errores que conviene reintentar: saturación o JSON mal generado por el modelo."""
    if response.status_code in (429, 500, 502, 503, 504):
        return True
    return response.status_code == 400 and "json_validate_failed" in response.text


def _retry_delay(response: httpx.Response) -> float:
    """Segundos que Groq pide esperar (retry-after), con un máximo de 8.

    Si pide más, conviene pasar al modelo de respaldo en vez de dejar esperando al estudiante.
    """
    try:
        return min(float(response.headers["retry-after"]) + 0.5, 8.0)
    except (KeyError, ValueError):
        return 0.5


class GroqProvider(LLMProvider):
    """Implementación de LLMProvider usando la API REST de Groq vía httpx."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._external_client = client
        self.semaphore = asyncio.Semaphore(self.settings.max_concurrent_llm)

    async def _post_chat(
        self,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float,
        image: Optional[str] = None,
    ) -> dict[str, Any]:
        schema_json = json.dumps(response_schema.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_prompt}\n\n"
            f"Responde ÚNICAMENTE con un objeto JSON válido que cumpla este esquema:\n{schema_json}"
        )
        content: Any = user_prompt
        if image:
            content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": image}},
            ]
        payload = {
            "model": model_name,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": full_system},
                {"role": "user", "content": content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.settings.groq_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.groq_base_url.rstrip('/')}/chat/completions"

        if self._external_client is not None:
            resp = await self._external_client.post(
                url, json=payload, headers=headers, timeout=self.settings.llm_timeout_seconds
            )
        else:
            async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
                resp = await client.post(url, json=payload, headers=headers)

        if resp.status_code != 200:
            get_quota_tracker().record_error(
                "groq", f"HTTP {resp.status_code}", is_429=(resp.status_code == 429)
            )
            raise httpx.HTTPStatusError(
                f"Groq HTTP {resp.status_code}: {resp.text[:300]}",
                request=resp.request,
                response=resp,
            )
        payload_json = resp.json()
        get_quota_tracker().record_success("groq", model_name, headers=resp.headers)
        return payload_json

    async def _invoke_with_resilience(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float,
        image: Optional[str] = None,
    ) -> tuple[dict[str, Any], str, bool]:
        primary = self.settings.groq_primary_model
        fallback = self.settings.groq_fallback_model
        if image:  # Los modelos de texto no leen imágenes
            primary = fallback = self.settings.groq_vision_model
        last_exc: Optional[Exception] = None

        for attempt in range(2):
            try:
                async with self.semaphore:
                    data = await self._post_chat(
                        primary, system_prompt, user_prompt, response_schema, temperature, image
                    )
                return data, primary, False
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if not _is_retryable(exc.response):
                    raise LLMUpstreamError(f"Error no recuperable en Groq: {exc}") from exc
                if attempt == 0:
                    await asyncio.sleep(_retry_delay(exc.response))
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                last_exc = exc
                if attempt == 0:
                    await asyncio.sleep(0.5)

        try:
            async with self.semaphore:
                data = await self._post_chat(
                    fallback, system_prompt, user_prompt, response_schema, temperature, image
                )
            return data, fallback, True
        except Exception as exc:
            raise LLMUpstreamError(
                f"Fallo en Groq principal ({primary}) y respaldo ({fallback}): {last_exc} / {exc}"
            ) from exc

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        image: Optional[str] = None,
    ) -> LLMResult[T]:
        """Genera salida estructurada en Groq con validación Pydantic y Self-Healing."""
        start = time.perf_counter()
        current_prompt = user_prompt
        format_retries = 0
        used_fallback = False
        last_validation_error: Optional[Exception] = None

        for retry in range(self.settings.max_format_retries + 1):
            data, model_used, step_fallback = await self._invoke_with_resilience(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                response_schema=response_schema,
                temperature=temperature,
                image=image,
            )
            used_fallback = used_fallback or step_fallback

            choices = data.get("choices") or []
            raw_text = (choices[0].get("message", {}).get("content") or "") if choices else ""
            try:
                parsed = response_schema.model_validate_json(raw_text)
                latency_ms = int((time.perf_counter() - start) * 1000)
                usage = data.get("usage") or {}
                return LLMResult(
                    parsed=parsed,
                    model_used=model_used,
                    latency_ms=latency_ms,
                    tokens_in=usage.get("prompt_tokens"),
                    tokens_out=usage.get("completion_tokens"),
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
            f"Salida inválida de Groq tras {self.settings.max_format_retries} reintentos de formato: {last_validation_error}",
            error_code="ERROR_SCHEMA",
        )
