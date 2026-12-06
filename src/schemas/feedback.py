"""Contratos de retroalimentación pedagógica (Subagente Tutor Guía)."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class TutorInput(BaseModel):
    """Entrada del Subagente Tutor. Nunca incluye model_solution ni critical_cases."""

    statement: str
    key_concepts: list[str]
    # Entero 1..3 (no Literal): la librería de Gemini no convierte enums numéricos
    hint_level: int = Field(ge=1, le=3)
    diagnostics_summary: Optional[str] = None
    failed_edge_cases: list[str] = Field(default_factory=list)
    error_category: Optional[str] = None
    student_code: Optional[str] = None


class FeedbackSchema(BaseModel):
    """Salida estructurada del Subagente Tutor Guía."""

    # Entero 1..3 (no Literal): la librería de Gemini no convierte enums numéricos
    hint_level: int = Field(ge=1, le=3)
    socratic_question: str = Field(min_length=10)
    pedagogical_tip: str = Field(min_length=10)
    recommended_readings: list[str] = Field(min_length=1)


class HintResponse(BaseModel):
    """Respuesta al solicitar una pista explícita vía POST /exercises/{id}/hints."""

    exercise_id: str
    hints_given: int = Field(ge=1, le=3)
    feedback: FeedbackSchema
