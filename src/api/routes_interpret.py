"""Interpreta la materia o el tema que escribe el estudiante, antes de usarlos."""

import asyncio

from fastapi import APIRouter, Depends

from src.agents.guards import input_guard
from src.agents.interprete import interpret
from src.api.deps import get_llm_provider
from src.providers.base import LLMProvider, LLMUpstreamError
from src.schemas.interpretacion import Interpretacion, InterpretRequest

router = APIRouter(tags=["Sessions"])


@router.post("/interpret", response_model=Interpretacion)
async def interpret_text(
    payload: InterpretRequest, provider: LLMProvider = Depends(get_llm_provider)
) -> Interpretacion:
    """Corrige errores de tipeo ("mate discrtw" -> "Matemática Discreta") o propone opciones.

    Nunca bloquea al estudiante: si la IA no responde, o el texto es sospechoso,
    devuelve lo que escribió tal cual.
    """
    text = payload.text.strip()
    as_is = Interpretacion(corrected=text, confident=True, suggestions=[])
    passed, _ = await asyncio.to_thread(input_guard, "GENERATE", None, text)
    if not passed:
        return as_is
    try:
        result = await interpret(provider, text, payload.kind, payload.course)
    except LLMUpstreamError:
        return as_is
    found = result.parsed
    suggestions = [s.strip() for s in found.suggestions if s.strip()][:3]
    if not found.confident and not suggestions:
        # No reconoció nada: mejor dejar lo que escribió que inventar
        return as_is
    return Interpretacion(
        corrected=found.corrected.strip()[:80 if payload.kind == "materia" else 100],
        confident=found.confident,
        suggestions=[] if found.confident else suggestions,
    )
