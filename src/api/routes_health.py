"""Endpoint de salud del servicio."""

from fastapi import APIRouter

from src.config import get_settings

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Retorna el estado operativo del servicio y los modelos configurados."""
    settings = get_settings()
    return {
        "status": "ok",
        "primary_model": settings.primary_model,
        "fallback_model": settings.fallback_model,
    }
