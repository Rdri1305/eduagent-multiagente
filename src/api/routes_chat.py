"""Endpoint del chat de estudio: coordina al Asistente y, si hace falta, al Generador."""

import asyncio
import re
import time
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.asistente import AGENT_NAME, answer_student
from src.agents.guards import input_guard
from src.api.deps import get_llm_provider
from src.api.routes_sessions import (
    _ERROR_RESPONSES,
    _error,
    _upstream_trace_status,
    create_exercise,
)
from src.db.database import get_db
from src.db.models import MensajeChat, SesionAprendizaje
from src.db.traces import log_llm_result, log_trace
from src.providers.base import LLMProvider, LLMUpstreamError
from src.schemas import CreateExerciseRequest, ExercisePublicSchema
from src.schemas.chat import ChatRequest, ChatResponse

MAX_HISTORY = 8
MAX_GRADED = 3

router = APIRouter(prefix="/sessions", tags=["Chat"])


@router.post("/{session_id}/chat", response_model=ChatResponse, responses=_ERROR_RESPONSES)
async def chat(
    session_id: UUID,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    provider: LLMProvider = Depends(get_llm_provider),
):
    """Responde al estudiante y le crea un ejercicio si pidió practicar."""
    sesion = db.get(SesionAprendizaje, session_id)
    if sesion is None:
        return _error(404, "SESSION_NOT_FOUND", f"La sesión {session_id} no existe.")

    passed, reason = await asyncio.to_thread(input_guard, "EVALUATE", payload.message, None)
    if passed and re.search(r"</\s*mensaje\s*>", payload.message, re.IGNORECASE):
        passed = False
        reason = "INPUT_REJECTED_SECURITY: Etiqueta de cierre </mensaje> no permitida."
    if not passed:
        log_trace(
            db,
            session_id=sesion.id,
            step_id=f"input_guard-{uuid.uuid4().hex[:12]}",
            agente="input_guard",
            modelo_usado=None,
            latencia_ms=0,
            tokens_in=None,
            tokens_out=None,
            estado="REJECTED_GUARD",
            detalle=reason,
        )
        return _error(400, "INPUT_REJECTED_SECURITY", "El mensaje fue rechazado por seguridad.")

    recent = db.scalars(
        select(MensajeChat)
        .where(MensajeChat.sesion_id == sesion.id)
        .order_by(MensajeChat.id.desc())
        .limit(MAX_HISTORY)
    ).all()
    graded = [e.enunciado[:800] for e in sesion.ejercicios if e.estado == "ACTIVE"]

    start = time.perf_counter()
    try:
        result = await answer_student(
            provider,
            course=sesion.curso,
            history=[(m.rol, m.contenido) for m in reversed(recent)],
            message=payload.message,
            reveal_answer=payload.reveal_answer,
            graded_exercises=graded[-MAX_GRADED:],
            image=payload.image,
        )
    except LLMUpstreamError as exc:
        if exc.error_code == "PROVIDER_NOT_CONFIGURED":
            return _error(503, exc.error_code, str(exc))
        log_trace(
            db,
            session_id=sesion.id,
            step_id=f"{AGENT_NAME}-{uuid.uuid4().hex[:12]}",
            agente=AGENT_NAME,
            modelo_usado=None,
            latencia_ms=int((time.perf_counter() - start) * 1000),
            tokens_in=None,
            tokens_out=None,
            estado=_upstream_trace_status(exc),
            detalle=str(exc)[:1000],
        )
        return _error(
            503,
            "UPSTREAM_UNAVAILABLE",
            "El asistente no está disponible. Espera un minuto y vuelve a intentar.",
        )

    reply = result.parsed.reply
    topic = (result.parsed.practice_topic or "").strip()
    if len(topic) >= 2:  # El ejercicio lo escribe el Generador, no el Asistente
        reply = f"Claro, vamos a practicar: {topic}."
    # La captura no se guarda: solo queda el texto de la conversación.
    db.add(MensajeChat(sesion_id=sesion.id, rol="estudiante", contenido=payload.message))
    db.add(MensajeChat(sesion_id=sesion.id, rol="asistente", contenido=reply))
    log_llm_result(db, session_id=sesion.id, agente=AGENT_NAME, result=result, commit=False)
    db.commit()

    exercise = None
    if len(topic) >= 2:
        created = await create_exercise(
            session_id, CreateExerciseRequest(topic=topic), db, provider
        )
        if isinstance(created, ExercisePublicSchema):
            exercise = created
        else:
            reply += "\n\nNo pude crear el ejercicio. Espera un minuto y pídemelo otra vez."
    return ChatResponse(reply=reply, exercise=exercise)
