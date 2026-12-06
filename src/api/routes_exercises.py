
"""Endpoints de intentos y pistas (Parte 5)."""

from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import UnconfiguredProvider, get_llm_provider
from src.db.database import get_db
from src.db.models import Ejercicio
from src.schemas import (
    AttemptResponse,
    HintResponse,
    SubmitAttemptRequest,
)
from src.graph.adapters import build_graph_agents
from src.graph.audit import register_execution
from src.graph.service import execute_graph
from src.graph.persistence import save_attempt, save_hint


router = APIRouter(prefix="/exercises", tags=["Exercises"])


def get_active_exercise(exercise_id, db):
    exercise = db.get(Ejercicio, exercise_id)

    if exercise is None:
        raise HTTPException(
            status_code=404,
            detail="Ejercicio no encontrado",
        )

    if exercise.estado != "ACTIVE":
        raise HTTPException(
            status_code=409,
            detail="El ejercicio no esta activo",
        )

    return exercise


def build_state(exercise, action, student_code=None):
    return {
        "session_id": str(exercise.sesion_id),
        "exercise_id": exercise.id,
        "action": action,
        "topic": exercise.tema,
        "difficulty": exercise.sesion.dificultad_actual,
        "exercise_internal": {
            "exercise_id": exercise.id,
            "topic": exercise.tema,
            "difficulty": exercise.dificultad,
            "statement": exercise.enunciado,
            "constraints": exercise.restricciones,
            "sample_cases": exercise.sample_cases,
            "key_concepts": exercise.key_concepts,
            "critical_cases": exercise.critical_cases,
            "model_solution": exercise.solucion_modelo,
        },
        "hints_given": exercise.hints_given,
        "attempts_count": exercise.attempts_count,
        "exercise_status": exercise.estado,
        "student_code": student_code,
        "guard_passed": False,
        "guard_reason": None,
        "evaluation": None,
        "feedback": None,
        "escalated_to_teacher": False,
        "error_code": None,
        "error_message": None,
    }


def get_graph_agents(image=None):
    provider = get_llm_provider()
    if isinstance(provider, UnconfiguredProvider):
        raise HTTPException(
            status_code=503,
            detail="No hay API key configurada (GEMINI_API_KEY o GROQ_API_KEY) en el archivo .env.",
        )
    return build_graph_agents(provider, image=image)


def validate_graph_result(result):
    error_code = result.get("error_code")

    if error_code == "SECURITY_ERROR":
        raise HTTPException(
            status_code=400,
            detail="Solicitud rechazada por seguridad",
        )

    if error_code == "HINT_LIMIT":
        raise HTTPException(
            status_code=409,
            detail="Limite de pistas alcanzado",
        )

    if error_code:
        raise HTTPException(
            status_code=502,
            detail="Error durante la ejecucion del agente",
        )


@router.post(
    "/{exercise_id}/attempts",
    response_model=AttemptResponse,
)
def submit_attempt(
    exercise_id: str,
    payload: SubmitAttemptRequest,
    db: Session = Depends(get_db),
):
    exercise = get_active_exercise(exercise_id, db)

    if exercise.attempts_count >= 3:
        raise HTTPException(
            status_code=409,
            detail="Limite de intentos alcanzado",
        )

    # La foto va directo al Verificador: no entra al estado del grafo ni se guarda.
    agents = get_graph_agents(image=payload.image)

    state = build_state(
        exercise,
        "EVALUATE",
        payload.answer_text,
    )

    try:
        start = perf_counter()
        result = execute_graph(state, agents)
        elapsed_ms = (perf_counter() - start) * 1000

        validate_graph_result(result)

        response = save_attempt(
            db,
            exercise,
            result,
            payload.answer_text,
        )

        register_execution(
            db, exercise, "EVALUATE", elapsed_ms, agents.get("calls", ())
        )

        db.commit()
        return response

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="No se pudo procesar el intento",
        ) from exc


@router.post(
    "/{exercise_id}/hints",
    response_model=HintResponse,
)
def request_hint(
    exercise_id: str,
    db: Session = Depends(get_db),
):
    exercise = get_active_exercise(exercise_id, db)

    if exercise.hints_given >= 3:
        raise HTTPException(
            status_code=409,
            detail="Limite de pistas alcanzado",
        )

    agents = get_graph_agents()
    state = build_state(exercise, "HINT")

    try:
        start = perf_counter()
        result = execute_graph(state, agents)
        elapsed_ms = (perf_counter() - start) * 1000

        validate_graph_result(result)

        response = save_hint(db, exercise, result)

        register_execution(
            db, exercise, "HINT", elapsed_ms, agents.get("calls", ())
        )

        db.commit()
        return response

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="No se pudo generar la pista",
        ) from exc
