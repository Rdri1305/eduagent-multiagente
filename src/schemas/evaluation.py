"""Contratos de evaluación lógica (Subagente Verificador y RN-03)."""

from typing import Optional
from pydantic import BaseModel, Field, model_validator

from src.schemas.common import Difficulty, ErrorCategory, ExerciseStatus
from src.schemas.feedback import FeedbackSchema


class VerifierInput(BaseModel):
    """Entrada del Subagente Verificador Lógico."""

    statement: str
    constraints: list[str]
    critical_cases: list[str]
    model_solution: str
    student_code: str = Field(min_length=1, max_length=8000)


class RubricBreakdown(BaseModel):
    """Desglose cuantitativo de la rúbrica analítica 50/30/20 (RN-03)."""

    accuracy: float = Field(ge=0.0, le=50.0)
    reasoning: float = Field(ge=0.0, le=30.0)
    clarity: float = Field(ge=0.0, le=20.0)


class DiagnosticsSchema(BaseModel):
    """Diagnóstico técnico emitido por el Verificador."""

    summary: str = Field(min_length=5)
    failed_edge_cases: list[str] = Field(default_factory=list)


class EvaluationSchema(BaseModel):
    """Salida estructurada del Subagente Verificador con invariantes RN-03."""

    is_correct: bool
    score: float = Field(ge=0.0, le=100.0)
    rubric: RubricBreakdown
    syntax_valid: bool
    diagnostics: DiagnosticsSchema
    detected_complexity: str
    error_category: ErrorCategory

    @model_validator(mode="after")
    def validate_rubric_and_threshold(self) -> "EvaluationSchema":
        """Verifica coherencia de suma 50/30/20, umbral RN-03 y categoría de error."""
        rubric_sum = round(
            self.rubric.accuracy + self.rubric.reasoning + self.rubric.clarity, 2
        )
        if abs(self.score - rubric_sum) > 0.1:
            raise ValueError(
                f"score ({self.score}) debe coincidir con la suma de la rúbrica ({rubric_sum})."
            )
        self.score = rubric_sum

        expected_correct = (
            self.score >= 70.0
            and self.syntax_valid
            and len(self.diagnostics.failed_edge_cases) == 0
        )
        if self.is_correct != expected_correct:
            raise ValueError(
                f"is_correct ({self.is_correct}) contradice RN-03 (esperado: {expected_correct})."
            )

        if not self.is_correct and self.error_category == "NONE":
            raise ValueError(
                "error_category no puede ser 'NONE' cuando is_correct es False."
            )
        return self


class SubmitAttemptRequest(BaseModel):
    """Solicitud de envío de solución del estudiante."""

    source_code: str = Field(min_length=1, max_length=8000)


class AttemptResponse(BaseModel):
    """Respuesta unificada del Orquestador al enviar un intento (CU-02)."""

    attempt_number: int = Field(ge=1, le=3)
    exercise_status: ExerciseStatus
    evaluation: EvaluationSchema
    feedback: Optional[FeedbackSchema] = None
    next_recommended_difficulty: Difficulty
    escalated_to_teacher: bool
