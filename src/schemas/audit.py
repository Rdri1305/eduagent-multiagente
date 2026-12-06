"""Contratos del panel docente y auditoría (CU-04 / CU-05)."""

from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field

from src.schemas.common import ExerciseStatus


class TeacherResolutionRequest(BaseModel):
    """Solicitud del docente para cerrar/comentar un caso escalado."""

    teacher_id: UUID
    teacher_note: str = Field(min_length=5, max_length=2000)


class TeacherResolutionResponse(BaseModel):
    """Confirmación de revisión docente."""

    exercise_id: str
    status: ExerciseStatus
    teacher_note: str


class AuditMetrics(BaseModel):
    """Métricas agregadas de aprendizaje y rendimiento."""

    total_sessions: int
    total_attempts: int
    solve_rate: float
    average_score: float
    average_latency_ms: float
    top_error_categories: dict[str, int]
    total_students: int = 0


class EscalatedExerciseItem(BaseModel):
    """Resumen de un ejercicio escalado para el panel docente."""

    exercise_id: str
    session_id: str
    topic: str
    attempts_count: int
    hints_given: int
    status: ExerciseStatus
    # Contexto para que el docente entienda el caso sin buscar en la base
    student_name: Optional[str] = None
    course: Optional[str] = None
    statement: Optional[str] = None
    last_answer: Optional[str] = None
    last_diagnosis: Optional[str] = None
    last_score: Optional[float] = None


class TraceItem(BaseModel):
    """Elemento de traza de ejecución para observabilidad."""

    step_id: str
    agent: str
    model_used: Optional[str] = None
    latency_ms: int
    status: str
    timestamp: datetime
    student_name: Optional[str] = None
    course: Optional[str] = None


class StudentProgressItem(BaseModel):
    """Avance de un estudiante, para el panel docente."""

    name: str
    email: str
    courses: list[str]
    exercises: int
    solved: int
    escalated: int
    average_score: Optional[float] = None


class AuditSummaryResponse(BaseModel):
    """Respuesta completa de GET /audit."""

    metrics: AuditMetrics
    escalated_exercises: list[EscalatedExerciseItem]
    traces: list[TraceItem]
    students: list[StudentProgressItem] = []
