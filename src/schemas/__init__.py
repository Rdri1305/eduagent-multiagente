"""Contratos Pydantic compartidos según specs/04-api-openapi.yaml y specs/05-agentes/."""

from src.schemas.common import (
    Difficulty,
    ErrorCategory,
    ErrorResponse,
    ExerciseStatus,
    SessionStatus,
    TraceStatus,
)
from src.schemas.session import CreateSessionRequest, SessionResponse
from src.schemas.exercise import (
    CreateExerciseRequest,
    ExerciseInternalSchema,
    ExercisePublicSchema,
    GeneratorInput,
    SampleCase,
)
from src.schemas.evaluation import (
    AttemptResponse,
    DiagnosticsSchema,
    EvaluationSchema,
    RubricBreakdown,
    SubmitAttemptRequest,
    VerifierInput,
)
from src.schemas.feedback import FeedbackSchema, HintResponse, TutorInput
from src.schemas.audit import (
    AuditMetrics,
    AuditSummaryResponse,
    EscalatedExerciseItem,
    TeacherResolutionRequest,
    TeacherResolutionResponse,
    TraceItem,
)

__all__ = [
    "Difficulty",
    "SessionStatus",
    "ExerciseStatus",
    "ErrorCategory",
    "TraceStatus",
    "ErrorResponse",
    "CreateSessionRequest",
    "SessionResponse",
    "SampleCase",
    "GeneratorInput",
    "ExerciseInternalSchema",
    "ExercisePublicSchema",
    "CreateExerciseRequest",
    "VerifierInput",
    "RubricBreakdown",
    "DiagnosticsSchema",
    "EvaluationSchema",
    "SubmitAttemptRequest",
    "AttemptResponse",
    "TutorInput",
    "FeedbackSchema",
    "HintResponse",
    "TeacherResolutionRequest",
    "TeacherResolutionResponse",
    "AuditMetrics",
    "EscalatedExerciseItem",
    "TraceItem",
    "AuditSummaryResponse",
]
