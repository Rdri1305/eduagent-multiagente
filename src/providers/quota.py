"""Seguimiento en memoria de cuota, límites y preferencia de proveedor IA."""

from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Literal, Mapping, Optional

ProviderChoice = Literal["auto", "gemini", "groq"]


@dataclass
class ProviderQuotaState:
    """Estado operativo y métricas de cuota de un proveedor."""

    requests_ok: int = 0
    rate_limits_429: int = 0
    last_model_used: Optional[str] = None
    last_error: Optional[str] = None
    remaining_requests: Optional[int] = None
    limit_requests: Optional[int] = None
    remaining_tokens: Optional[int] = None
    limit_tokens: Optional[int] = None
    reset_requests: Optional[str] = None


def _parse_int(val: Optional[str]) -> Optional[int]:
    if val is None:
        return None
    try:
        return int(val)
    except ValueError:
        return None


class QuotaTracker:
    """Registro thread-safe de cuota y selector de proveedor activo."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._preference: ProviderChoice = "auto"
        self._states: dict[str, ProviderQuotaState] = {
            "gemini": ProviderQuotaState(),
            "groq": ProviderQuotaState(),
        }

    def get_preference(self) -> ProviderChoice:
        with self._lock:
            return self._preference

    def set_preference(self, preference: ProviderChoice) -> ProviderChoice:
        with self._lock:
            self._preference = preference
            return self._preference

    def record_success(
        self,
        provider: str,
        model_used: str,
        headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        with self._lock:
            st = self._states.setdefault(provider, ProviderQuotaState())
            st.requests_ok += 1
            st.last_model_used = model_used
            st.last_error = None
            if headers:
                rem_req = _parse_int(headers.get("x-ratelimit-remaining-requests"))
                lim_req = _parse_int(headers.get("x-ratelimit-limit-requests"))
                rem_tok = _parse_int(headers.get("x-ratelimit-remaining-tokens"))
                lim_tok = _parse_int(headers.get("x-ratelimit-limit-tokens"))
                reset_req = headers.get("x-ratelimit-reset-requests")
                if rem_req is not None:
                    st.remaining_requests = rem_req
                if lim_req is not None:
                    st.limit_requests = lim_req
                if rem_tok is not None:
                    st.remaining_tokens = rem_tok
                if lim_tok is not None:
                    st.limit_tokens = lim_tok
                if reset_req is not None:
                    st.reset_requests = reset_req

    def record_error(self, provider: str, message: str, is_429: bool = False) -> None:
        with self._lock:
            st = self._states.setdefault(provider, ProviderQuotaState())
            if is_429:
                st.rate_limits_429 += 1
            st.last_error = message[:200]

    def snapshot(self, settings: Any) -> dict[str, Any]:
        has_gemini = bool(
            settings.gemini_api_key and settings.gemini_api_key != "tu_api_key_aqui"
        )
        has_groq = bool(
            settings.groq_api_key and settings.groq_api_key != "tu_groq_api_key_aqui"
        )
        with self._lock:
            gem = self._states["gemini"]
            grq = self._states["groq"]
            return {
                "selected_provider": self._preference,
                "gemini": {
                    "configured": has_gemini,
                    "primary_model": settings.primary_model,
                    "fallback_model": settings.fallback_model,
                    "requests_ok": gem.requests_ok,
                    "rate_limits_429": gem.rate_limits_429,
                    "last_model_used": gem.last_model_used,
                    "last_error": gem.last_error,
                },
                "groq": {
                    "configured": has_groq,
                    "primary_model": settings.groq_primary_model,
                    "fallback_model": settings.groq_fallback_model,
                    "requests_ok": grq.requests_ok,
                    "rate_limits_429": grq.rate_limits_429,
                    "remaining_requests": grq.remaining_requests,
                    "limit_requests": grq.limit_requests,
                    "remaining_tokens": grq.remaining_tokens,
                    "limit_tokens": grq.limit_tokens,
                    "reset_requests": grq.reset_requests,
                    "last_model_used": grq.last_model_used,
                    "last_error": grq.last_error,
                },
            }


_TRACKER = QuotaTracker()


def get_quota_tracker() -> QuotaTracker:
    return _TRACKER
