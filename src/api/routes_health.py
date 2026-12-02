"""Endpoint de salud del servicio, cuota y selector de proveedor IA."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.config import get_settings
from src.providers.quota import ProviderChoice, get_quota_tracker

router = APIRouter(tags=["Health"])


class SelectProviderRequest(BaseModel):
    provider: ProviderChoice


@router.get("/health")
def health_check() -> dict[str, Any]:
    """Retorna el estado operativo del servicio, modelos y cuota por proveedor."""
    settings = get_settings()
    snap = get_quota_tracker().snapshot(settings)
    return {
        "status": "ok",
        "primary_model": settings.primary_model,
        "fallback_model": settings.fallback_model,
        "selected_provider": snap["selected_provider"],
        "providers": {
            "gemini": snap["gemini"],
            "groq": snap["groq"],
        },
    }


@router.post("/health/provider")
def select_provider(payload: SelectProviderRequest) -> dict[str, Any]:
    """Permite escoger manualmente el proveedor activo (auto, gemini o groq)."""
    settings = get_settings()
    tracker = get_quota_tracker()
    snap = tracker.snapshot(settings)

    if payload.provider == "gemini" and not snap["gemini"]["configured"]:
        raise HTTPException(status_code=400, detail="GEMINI_API_KEY no está configurada.")
    if payload.provider == "groq" and not snap["groq"]["configured"]:
        raise HTTPException(status_code=400, detail="GROQ_API_KEY no está configurada.")

    tracker.set_preference(payload.provider)
    return health_check()
