"""Contratos de sesión de aprendizaje (CU-01)."""

from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field

from src.schemas.common import Difficulty, SessionStatus


class CreateSessionRequest(BaseModel):
    """Solicitud para iniciar una sesión de aprendizaje."""

    student_name: str = Field(min_length=2, max_length=120)
    student_email: EmailStr
    course: str = Field(default="Estructuras de Datos", min_length=2, max_length=80)
    initial_difficulty: Difficulty = "basico"


class SessionResponse(BaseModel):
    """Respuesta pública al crear o consultar una sesión."""

    session_id: UUID
    student_id: UUID
    course: str = "Estructuras de Datos"
    current_difficulty: Difficulty
    status: SessionStatus
    started_at: datetime
