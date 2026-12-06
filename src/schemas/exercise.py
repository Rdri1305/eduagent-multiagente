"""Contratos de generación de ejercicios (Subagente Generador y API pública)."""

from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import Difficulty, ExerciseStatus


class SampleCase(BaseModel):
    """Caso de ejemplo visible para el estudiante."""

    model_config = ConfigDict(populate_by_name=True)

    in_: str = Field(alias="in")
    out: str


class GeneratorInput(BaseModel):
    """Entrada del Subagente Generador."""

    topic: str = Field(min_length=2, max_length=100)
    difficulty: Difficulty
    course: str = "Estructuras de Datos"
    previous_topics: list[str] = Field(default_factory=list)


class ExerciseInternalSchema(BaseModel):
    """Salida completa del Generador (uso interno: incluye model_solution)."""

    exercise_id: str
    topic: str
    difficulty: Difficulty
    statement: str = Field(min_length=20)
    constraints: list[str] = Field(min_length=1)
    # Solo en programación: en otras materias un ejemplo resuelto daría la respuesta.
    sample_cases: list[SampleCase] = Field(default_factory=list)
    key_concepts: list[str] = Field(min_length=1)
    critical_cases: list[str] = Field(min_length=1)
    model_solution: str = Field(min_length=10)


class ExercisePublicSchema(BaseModel):
    """Proyección pública del ejercicio (nunca expone model_solution ni critical_cases)."""

    exercise_id: str
    session_id: UUID
    topic: str
    difficulty: Difficulty
    statement: str
    constraints: list[str]
    sample_cases: list[SampleCase]
    status: ExerciseStatus
    hints_given: int = Field(ge=0, le=3)
    attempts_count: int = Field(ge=0, le=3)
    teacher_note: Optional[str] = None  # Comentario del docente tras revisar el caso


class CreateExerciseRequest(BaseModel):
    """Solicitud para generar un nuevo ejercicio en la sesión."""

    topic: str = Field(min_length=2, max_length=100)
    difficulty: Optional[Difficulty] = None
