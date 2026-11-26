"""Tipos enumerados comunes y esquema estándar de error."""

from typing import Literal
from pydantic import BaseModel

Difficulty = Literal["basico", "intermedio", "avanzado"]
SessionStatus = Literal["ACTIVE", "FINISHED"]
ExerciseStatus = Literal["ACTIVE", "SOLVED", "ESCALATED", "REVIEWED_BY_TEACHER"]
ErrorCategory = Literal[
    "NONE",
    "SYNTAX_ERROR",
    "LOGIC_BOUNDARY",
    "COMPLEXITY_SUBOPTIMAL",
    "INCOMPLETE_SOLUTION",
]
TraceStatus = Literal[
    "SUCCESS",
    "RETRY_FORMAT",
    "FALLBACK_MODEL",
    "REJECTED_GUARD",
    "ERROR_TIMEOUT",
    "ERROR_429",
    "ERROR_SCHEMA",
]


class ErrorResponse(BaseModel):
    """Formato estándar de error para respuestas HTTP 4xx/5xx."""

    error_code: str
    message: str
