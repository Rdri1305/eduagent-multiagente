"""Endpoints de sesiones y generación de ejercicios (Parte 2)."""

from uuid import UUID
from fastapi import APIRouter, HTTPException, status

from src.schemas import (
    CreateExerciseRequest,
    CreateSessionRequest,
    ExercisePublicSchema,
    SessionResponse,
)

router = APIRouter(prefix="/sessions", tags=["Sessions", "Exercises"])


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(payload: CreateSessionRequest) -> SessionResponse:
    """Inicia una nueva sesión de aprendizaje (pendiente Parte 2)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 2).",
    )


@router.post(
    "/{session_id}/exercises",
    response_model=ExercisePublicSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_exercise(
    session_id: UUID, payload: CreateExerciseRequest
) -> ExercisePublicSchema:
    """Genera un ejercicio parametrizado/adaptativo (pendiente Parte 2)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 2).",
    )
