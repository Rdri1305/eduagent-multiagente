"""Interpreta la materia o el tema que escribe el estudiante, antes de usarlos."""

import asyncio

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.agents.guards import input_guard
from src.agents.interprete import interpret
from src.api.deps import get_llm_provider
from src.db.cursos import catalogo, clave, nombre_canonico
from src.db.database import get_db
from src.providers.base import LLMProvider, LLMUpstreamError
from src.schemas.interpretacion import InterpretRequest, InterpretResponse

router = APIRouter(tags=["Sessions"])


@router.post("/interpret", response_model=InterpretResponse)
async def interpret_text(
    payload: InterpretRequest,
    provider: LLMProvider = Depends(get_llm_provider),
    db: Session = Depends(get_db),
) -> InterpretResponse:
    """Corrige errores de tipeo ("mate discrtw" -> "Matemática Discreta") o propone opciones.

    Si es una materia que dicta algún profesor, devuelve ese nombre exacto.
    Si no reconoce el texto, responde recognized=False para que el estudiante lo revise.
    Si la IA no responde, devuelve lo que escribió tal cual (nunca bloquea por una caída).
    """
    text = payload.text.strip()
    materia = payload.kind == "materia"
    known = catalogo(db) if materia else []
    if materia and known:
        exacto = nombre_canonico(db, text, solo_catalogo=True)
        if clave(exacto) in {clave(c) for c in known}:
            return InterpretResponse(corrected=exacto, confident=True, suggestions=[])

    no_reconocido = InterpretResponse(corrected=text, confident=False, suggestions=[], recognized=False)
    passed, _ = await asyncio.to_thread(input_guard, "GENERATE", None, text)
    if not passed:
        return no_reconocido
    try:
        result = await interpret(provider, text, payload.kind, payload.course, known)
    except LLMUpstreamError:
        return InterpretResponse(corrected=text, confident=True, suggestions=[])
    found = result.parsed
    limite = 80 if materia else 100
    suggestions = [s.strip()[:limite] for s in found.suggestions if s.strip()][:3]
    if not found.confident and not suggestions:
        return no_reconocido
    corrected = found.corrected.strip()[:limite]
    if materia:
        corrected = nombre_canonico(db, corrected)
        suggestions = list(dict.fromkeys(nombre_canonico(db, s) for s in suggestions))
    return InterpretResponse(
        corrected=corrected,
        confident=found.confident,
        suggestions=[] if found.confident else suggestions,
    )
