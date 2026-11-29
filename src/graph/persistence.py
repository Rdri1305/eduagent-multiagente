"""Persistencia de resultados del orquestador."""

from src.db.models import (
    IntentoEntrega,
    EvaluacionAnalitica,
    FeedbackPedagogico,
)
from src.schemas import AttemptResponse, HintResponse
from src.schemas.evaluation import EvaluationSchema
from src.schemas.feedback import FeedbackSchema


def save_feedback(db, exercise, feedback, attempt_id=None):
    data = FeedbackSchema.model_validate(feedback)

    record = FeedbackPedagogico(
        ejercicio_id=exercise.id,
        intento_id=attempt_id,
        nivel_pista=data.hint_level,
        pregunta_socratica=data.socratic_question,
        explicacion_pedagogica=data.pedagogical_tip,
        temas_repaso=data.recommended_readings,
    )

    db.add(record)


def save_attempt(db, exercise, state, source_code):
    evaluation = EvaluationSchema.model_validate(
        state["evaluation"]
    )

    response = AttemptResponse(
        attempt_number=state["attempts_count"],
        exercise_status=state["exercise_status"],
        evaluation=evaluation,
        feedback=state.get("feedback"),
        next_recommended_difficulty=state["difficulty"],
        escalated_to_teacher=state["escalated_to_teacher"],
    )

    attempt = IntentoEntrega(
        ejercicio_id=exercise.id,
        numero_intento=state["attempts_count"],
        codigo_fuente=source_code,
    )

    db.add(attempt)
    db.flush()

    record = EvaluacionAnalitica(
        intento_id=attempt.id,
        puntaje_total=evaluation.score,
        rubrica_accuracy=evaluation.rubric.accuracy,
        rubrica_reasoning=evaluation.rubric.reasoning,
        rubrica_clarity=evaluation.rubric.clarity,
        es_correcto=evaluation.is_correct,
        syntax_valid=evaluation.syntax_valid,
        diagnostico_error=evaluation.diagnostics.summary,
        failed_edge_cases=evaluation.diagnostics.failed_edge_cases,
        complejidad_detectada=evaluation.detected_complexity,
        categoria_error=evaluation.error_category,
    )

    db.add(record)

    if state.get("feedback"):
        save_feedback(
            db,
            exercise,
            state["feedback"],
            attempt.id,
        )

    exercise.attempts_count = state["attempts_count"]
    exercise.hints_given = state["hints_given"]
    exercise.estado = state["exercise_status"]

    exercise.sesion.intentos_totales += 1
    exercise.sesion.dificultad_actual = state["difficulty"]

    return response


def save_hint(db, exercise, state):
    response = HintResponse(
        exercise_id=exercise.id,
        hints_given=state["hints_given"],
        feedback=state["feedback"],
    )

    save_feedback(
        db,
        exercise,
        state["feedback"],
    )

    exercise.hints_given = state["hints_given"]

    return response