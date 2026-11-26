"""Endpoints del panel docente y trazabilidad (Parte 5)."""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, HTTPException, Query, status

from src.schemas import (
    AuditSummaryResponse,
    ExerciseStatus,
    TeacherResolutionRequest,
    TeacherResolutionResponse,
)

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("", response_model=AuditSummaryResponse)
def get_audit_summary(
    session_id: Optional[UUID] = None,
    status_filter: Optional[ExerciseStatus] = Query(default=None, alias="status"),
) -> AuditSummaryResponse:
    """Consulta métricas, trazas y casos escalados (pendiente Parte 5)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 5).",
    )


@router.post(
    "/escalations/{exercise_id}/resolve", response_model=TeacherResolutionResponse
)
def resolve_escalation(
    exercise_id: str, payload: TeacherResolutionRequest
) -> TeacherResolutionResponse:
    """Registra la resolución humana del docente (pendiente Parte 5)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Pendiente de implementación (Parte 5).",
    )
