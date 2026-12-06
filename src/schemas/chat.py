"""Contratos del chat de estudio (Subagente Asistente)."""

from typing import Optional

from pydantic import BaseModel, Field

from src.schemas.exercise import ExercisePublicSchema


class ChatRequest(BaseModel):
    """Mensaje del estudiante. `image` es una captura opcional y no se guarda."""

    message: str = Field(min_length=1, max_length=2000)
    reveal_answer: bool = False
    image: Optional[str] = Field(
        default=None,
        max_length=4_000_000,
        pattern=r"^data:image/(png|jpeg);base64,",
    )


class AssistantReply(BaseModel):
    """Salida estructurada del Subagente Asistente."""

    reply: str = Field(min_length=1)
    practice_topic: Optional[str] = Field(default=None, max_length=100)


class ChatResponse(BaseModel):
    """Respuesta al estudiante; incluye un ejercicio si pidió practicar."""

    reply: str
    exercise: Optional[ExercisePublicSchema] = None
