"""Contratos de sesión de aprendizaje (CU-01)."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from src.schemas.common import Difficulty, SessionStatus
from src.schemas.exercise import ExercisePublicSchema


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
    student_name: str = ""
    resumed: bool = False  # True si se retomó una sesión anterior de la misma materia


class CourseProgress(BaseModel):
    """Una materia que el estudiante ya empezó, con su avance."""

    session_id: UUID
    course: str
    current_difficulty: Difficulty
    started_at: datetime
    exercises: int
    solved: int
    last_topic: Optional[str] = None


class ChatMessage(BaseModel):
    role: str
    content: str


class SessionHistory(BaseModel):
    """Lo que el estudiante hizo en una materia, para retomarlo otro día."""

    messages: list[ChatMessage]
    exercises: list[ExercisePublicSchema]


class ScorePoint(BaseModel):
    score: float
    topic: str
    date: datetime


class TopicProgress(BaseModel):
    topic: str
    exercises: int
    solved: int
    best_score: Optional[float] = None


class DayActivity(BaseModel):
    date: str  # AAAA-MM-DD (hora de Lima)
    active: bool


class ProgressSummary(BaseModel):
    """Resumen del avance del estudiante en una materia (vista «Mi avance»)."""

    course: str
    current_difficulty: Difficulty
    exercises: int
    solved: int
    reviewed: int
    attempts: int
    questions: int  # Preguntas hechas al tutor
    average_score: Optional[float] = None
    best_score: Optional[float] = None
    streak_days: int
    week: list[DayActivity]
    scores: list[ScorePoint]
    topics: list[TopicProgress]
