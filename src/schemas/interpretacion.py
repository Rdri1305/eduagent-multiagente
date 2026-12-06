"""Contratos del intérprete de materia y tema."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class InterpretRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100)
    kind: Literal["materia", "tema"] = "materia"
    course: Optional[str] = Field(default=None, max_length=80)


class Interpretacion(BaseModel):
    """Salida del intérprete (y respuesta de la API)."""

    corrected: str = Field(min_length=1, max_length=100)
    confident: bool
    suggestions: list[str] = Field(default_factory=list)  # Se recortan a 3 en la API


class InterpretResponse(Interpretacion):
    """Respuesta de la API: recognized=False si el texto no parece una materia o tema real."""

    recognized: bool = True
