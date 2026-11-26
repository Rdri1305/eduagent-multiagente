"""Endpoints de envío de intentos y solicitud de pistas (Parte 5)."""

from fastapi import APIRouter, HTTPException, status

from src.schemas import AttemptResponse, HintResponse, SubmitAttemptRequest

router = APIRouter(prefix="/exercises", tags=["Exercises"])


@router.post("/{exercise_id}/attempts", response_model=AttemptResponse)
async def submit_attempt(
    exercise_id: str, payload: SubmitAttemptRequest
) -> AttemptResponse:
    """Evalúa un intento del estudiante vía LangGraph (pendiente Parte 5)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 5).",
    )


@router.post("/{exercise_id}/hints", response_model=HintResponse)
async def request_hint(exercise_id: str) -> HintResponse:
    """Solicita una pista sin consumir intento (pendiente Parte 5)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 5).",
    )
