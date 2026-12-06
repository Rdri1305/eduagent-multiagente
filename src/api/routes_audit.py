"""Endpoints del panel docente y trazabilidad (Parte 5)."""

from collections import Counter
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.teacher_auth import require_teacher
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.db.models import (
    Ejercicio,
    Estudiante,
    EvaluacionAnalitica,
    IntentoEntrega,
    SesionAprendizaje,
    TrazaAuditoria,
)
from src.schemas import (
    AuditSummaryResponse,
    ExerciseStatus,
    TeacherResolutionRequest,
    TeacherResolutionResponse,
)
from src.schemas.audit import (
    AuditMetrics,
    EscalatedExerciseItem,
    StudentProgressItem,
    TraceItem,
)

# Solo el docente (con su código) puede ver el panel y resolver casos
router = APIRouter(prefix="/audit", tags=["Audit"], dependencies=[Depends(require_teacher)])


@router.get("", response_model=AuditSummaryResponse)
def get_audit_summary(
    session_id: Optional[UUID] = None,
    status_filter: Optional[ExerciseStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> AuditSummaryResponse:
    """Metricas globales, ejercicios escalados y trazas filtrables."""
    # --- Metricas globales ---
    total_sessions = db.query(SesionAprendizaje).count()
    total_attempts = db.query(IntentoEntrega).count()

    total_ex = db.query(Ejercicio).count()
    solved = db.query(Ejercicio).filter(Ejercicio.estado == "SOLVED").count()
    solve_rate = round(solved / total_ex, 4) if total_ex else 0.0

    evals = db.query(EvaluacionAnalitica).all()
    avg_score = (
        round(sum(e.puntaje_total for e in evals) / len(evals), 2) if evals else 0.0
    )

    lats = [
        t.latencia_ms
        for t in db.query(TrazaAuditoria).all()
        if t.latencia_ms is not None
    ]
    avg_latency = round(sum(lats) / len(lats), 2) if lats else 0.0

    cats = Counter(
        e.categoria_error
        for e in evals
        if e.categoria_error and e.categoria_error != "NONE"
    )
    top_errors = dict(cats.most_common(5))

    metrics = AuditMetrics(
        total_sessions=total_sessions,
        total_attempts=total_attempts,
        solve_rate=solve_rate,
        average_score=avg_score,
        average_latency_ms=avg_latency,
        top_error_categories=top_errors,
        total_students=db.query(Estudiante).count(),
    )
    sesiones = {s.id: s for s in db.query(SesionAprendizaje).all()}

    # --- Ejercicios escalados ---
    q_ex = db.query(Ejercicio).filter(Ejercicio.estado == "ESCALATED")
    if session_id:
        q_ex = q_ex.filter(Ejercicio.sesion_id == session_id)
    escalated_items = []
    for e in q_ex.all():
        ultimo = max(e.intentos, key=lambda i: i.numero_intento, default=None)
        evaluacion = ultimo.evaluacion if ultimo else None
        sesion = sesiones.get(e.sesion_id)
        escalated_items.append(
            EscalatedExerciseItem(
                exercise_id=e.id,
                session_id=str(e.sesion_id),
                topic=e.tema,
                attempts_count=e.attempts_count,
                hints_given=e.hints_given,
                status=e.estado,
                student_name=sesion.estudiante.nombre_completo if sesion else None,
                course=sesion.curso if sesion else None,
                statement=e.enunciado,
                last_answer=ultimo.codigo_fuente if ultimo else None,
                last_diagnosis=evaluacion.diagnostico_error if evaluacion else None,
                last_score=evaluacion.puntaje_total if evaluacion else None,
            )
        )

    # --- Trazas filtrables ---
    q_tr = db.query(TrazaAuditoria)
    if session_id:
        q_tr = q_tr.filter(TrazaAuditoria.session_id == session_id)
    if status_filter:
        q_tr = q_tr.filter(TrazaAuditoria.estado == status_filter)
    traces = [
        TraceItem(
            step_id=t.step_id,
            agent=t.agente,
            model_used=t.modelo_usado,
            latency_ms=t.latencia_ms,
            status=t.estado,
            timestamp=t.timestamp,
            student_name=(
                sesiones[t.session_id].estudiante.nombre_completo
                if t.session_id in sesiones
                else None
            ),
            course=sesiones[t.session_id].curso if t.session_id in sesiones else None,
        )
        for t in q_tr.order_by(TrazaAuditoria.timestamp.desc()).limit(200).all()
    ]

    return AuditSummaryResponse(
        metrics=metrics,
        escalated_exercises=escalated_items,
        traces=traces,
        students=_students_progress(db),
    )


def _students_progress(db: Session) -> list[StudentProgressItem]:
    """Una fila por estudiante: sus materias, ejercicios y nota promedio."""
    filas = []
    for est in db.query(Estudiante).all():
        ejercicios = [e for s in est.sesiones for e in s.ejercicios]
        notas = [
            i.evaluacion.puntaje_total
            for e in ejercicios
            for i in e.intentos
            if i.evaluacion is not None
        ]
        filas.append(
            StudentProgressItem(
                name=est.nombre_completo,
                email=est.correo_institucional,
                courses=sorted({s.curso for s in est.sesiones}),
                exercises=len(ejercicios),
                solved=sum(e.estado == "SOLVED" for e in ejercicios),
                escalated=sum(e.estado == "ESCALATED" for e in ejercicios),
                average_score=round(sum(notas) / len(notas), 1) if notas else None,
            )
        )
    filas.sort(key=lambda f: (-f.escalated, -f.exercises, f.name.lower()))
    return filas


@router.post(
    "/escalations/{exercise_id}/resolve", response_model=TeacherResolutionResponse
)
def resolve_escalation(
    exercise_id: str,
    payload: TeacherResolutionRequest,
    db: Session = Depends(get_db),
    teacher_id: UUID = Depends(require_teacher),
) -> TeacherResolutionResponse:
    """Registra la resolucion humana del docente."""
    if payload.teacher_id != teacher_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes resolver casos con tu propia cuenta.")
    ex = db.get(Ejercicio, exercise_id)
    if ex is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ejercicio no encontrado")
    if ex.estado != "ESCALATED":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "El ejercicio no esta en estado ESCALATED"
        )
    ex.estado = "REVIEWED_BY_TEACHER"
    ex.nota_docente = payload.teacher_note
    db.commit()
    db.refresh(ex)
    return TeacherResolutionResponse(
        exercise_id=ex.id, status=ex.estado, teacher_note=ex.nota_docente
    )