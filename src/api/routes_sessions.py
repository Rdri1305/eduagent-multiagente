"""Endpoints de sesiones y generación de ejercicios (Parte 2 — CU-01)."""

import asyncio
import time
import unicodedata
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.generador import AGENT_NAME, generate_exercise
from src.agents.guards import input_guard
from src.api.deps import get_llm_provider
from src.db.database import get_db
from src.db.models import Docente, Ejercicio, Estudiante, SesionAprendizaje
from src.db.traces import log_llm_result, log_trace
from src.providers.base import LLMProvider, LLMUpstreamError
from src.schemas import (
    CreateExerciseRequest,
    CreateSessionRequest,
    ErrorResponse,
    ExerciseInternalSchema,
    ExercisePublicSchema,
    GeneratorInput,
    SessionResponse,
    TraceStatus,
)

router = APIRouter(prefix="/sessions")

_ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Tema rechazado por input_guard"},
    404: {"model": ErrorResponse, "description": "Sesión no encontrada"},
    503: {"model": ErrorResponse, "description": "Proveedor IA no disponible"},
}


def _error(status_code: int, error_code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(error_code=error_code, message=message).model_dump(),
    )


def _upstream_trace_status(exc: LLMUpstreamError) -> TraceStatus:
    """Traduce el error del proveedor al estado de traza (specs/07 §2)."""
    if exc.error_code == "ERROR_SCHEMA":
        return "ERROR_SCHEMA"
    if isinstance(exc.__cause__, TimeoutError):
        return "ERROR_TIMEOUT"
    return "ERROR_429"


def _same_course(texto: str) -> str:
    """Clave para comparar materias sin mayúsculas ni tildes ("historia del peru" = "Historia del Perú")."""
    sin_tildes = unicodedata.normalize("NFKD", texto.strip().casefold())
    return " ".join("".join(c for c in sin_tildes if not unicodedata.combining(c)).split())


def _session_to_response(sesion: SesionAprendizaje, resumed: bool = False) -> SessionResponse:
    return SessionResponse(
        student_name=sesion.estudiante.nombre_completo,
        resumed=resumed,
        session_id=sesion.id,
        student_id=sesion.estudiante_id,
        course=sesion.curso,
        current_difficulty=sesion.dificultad_actual,
        status=sesion.estado,
        started_at=sesion.fecha_inicio,
    )


def to_public_schema(ejercicio: Ejercicio) -> ExercisePublicSchema:
    """Proyección pública: nunca expone model_solution, critical_cases ni key_concepts."""
    return ExercisePublicSchema(
        exercise_id=ejercicio.id,
        session_id=ejercicio.sesion_id,
        topic=ejercicio.tema,
        difficulty=ejercicio.dificultad,
        statement=ejercicio.enunciado,
        constraints=ejercicio.restricciones,
        sample_cases=ejercicio.sample_cases,
        status=ejercicio.estado,
        hints_given=ejercicio.hints_given,
        attempts_count=ejercicio.attempts_count,
        teacher_note=ejercicio.nota_docente,
    )


def _to_orm(exercise: ExerciseInternalSchema, session_id: UUID) -> Ejercicio:
    return Ejercicio(
        id=exercise.exercise_id,
        sesion_id=session_id,
        tema=exercise.topic,
        dificultad=exercise.difficulty,
        enunciado=exercise.statement,
        restricciones=exercise.constraints,
        sample_cases=[c.model_dump(by_alias=True) for c in exercise.sample_cases],
        key_concepts=exercise.key_concepts,
        critical_cases=exercise.critical_cases,
        solucion_modelo=exercise.model_solution,
    )


@router.post(
    "",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Sessions"],
)
def create_session(
    payload: CreateSessionRequest, db: Session = Depends(get_db)
) -> SessionResponse:
    """Inicia una sesión de aprendizaje; busca o crea al estudiante por su correo.

    Si el estudiante ya estudió esa materia, retoma esa sesión con todo su avance.
    """
    email = str(payload.student_email).lower()
    if db.scalar(select(Docente).where(Docente.correo_institucional == email)):
        return _error(
            409,
            "EMAIL_IS_TEACHER",
            "Ese correo pertenece a un docente. Entra con la opción «Soy docente».",
        )
    estudiante = db.scalar(
        select(Estudiante).where(Estudiante.correo_institucional == email)
    )
    if estudiante is None:
        estudiante = Estudiante(
            nombre_completo=payload.student_name,
            correo_institucional=email,
            nivel_habilidad=payload.initial_difficulty,
        )
        db.add(estudiante)
        db.flush()
    else:
        curso = _same_course(payload.course)
        anteriores = [s for s in estudiante.sesiones if _same_course(s.curso) == curso]
        if anteriores:
            return _session_to_response(max(anteriores, key=lambda s: s.fecha_inicio), resumed=True)

    sesion = SesionAprendizaje(
        estudiante_id=estudiante.id,
        curso=payload.course.strip(),
        dificultad_actual=payload.initial_difficulty,
    )
    db.add(sesion)
    db.commit()
    db.refresh(sesion)
    return _session_to_response(sesion)


@router.post(
    "/{session_id}/exercises",
    response_model=ExercisePublicSchema,
    status_code=status.HTTP_201_CREATED,
    responses=_ERROR_RESPONSES,
    tags=["Exercises"],
)
async def create_exercise(
    session_id: UUID,
    payload: CreateExerciseRequest,
    db: Session = Depends(get_db),
    provider: LLMProvider = Depends(get_llm_provider),
):
    """Genera un ejercicio con el Subagente Generador y devuelve solo su vista pública."""
    sesion = db.get(SesionAprendizaje, session_id)
    if sesion is None:
        return _error(404, "SESSION_NOT_FOUND", f"La sesión {session_id} no existe.")

    passed, _ = await asyncio.to_thread(input_guard, "GENERATE", None, payload.topic)
    if not passed:
        return _error(400, "INPUT_REJECTED_SECURITY", "El tema fue rechazado por seguridad.")

    generator_input = GeneratorInput(
        topic=payload.topic.strip(),
        difficulty=payload.difficulty or sesion.dificultad_actual,
        course=sesion.curso,
        previous_topics=[e.tema for e in sesion.ejercicios],
    )

    start = time.perf_counter()
    try:
        result = await generate_exercise(provider, generator_input)
    except LLMUpstreamError as exc:
        if exc.error_code == "PROVIDER_NOT_CONFIGURED":
            # Error de configuración del servidor: no hubo llamada al LLM que trazar.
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
            "El generador de ejercicios no está disponible. Intenta nuevamente en unos segundos.",
        )

    ejercicio = _to_orm(result.parsed, sesion.id)
    db.add(ejercicio)
    log_llm_result(
        db,
        session_id=sesion.id,
        agente=AGENT_NAME,
        result=result,
        detalle=f"exercise_id={ejercicio.id}",
        commit=False,
    )
    db.commit()
    db.refresh(ejercicio)
    return to_public_schema(ejercicio)
