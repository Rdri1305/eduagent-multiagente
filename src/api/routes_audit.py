"""Endpoints del panel docente y trazabilidad (Parte 5)."""

from collections import Counter
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.teacher_auth import require_teacher
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.db.cursos import clave, mismo_curso
from src.db.models import (
    Docente,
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


def _sesiones_del_docente(
    db: Session, teacher_id: UUID, course: Optional[str]
) -> list[SesionAprendizaje]:
    """Sesiones de los cursos que enseña el docente (o de uno solo, si lo filtra).

    Un docente sin cursos registrados (cuentas antiguas) ve todo.
    """
    docente = db.get(Docente, teacher_id)
    cursos = list(docente.cursos or []) if docente else []
    if course:
        cursos = [c for c in cursos if mismo_curso(c, course)] if cursos else [course]
        if not cursos:
            return []
    todas = db.query(SesionAprendizaje).all()
    if not cursos:
        return todas
    claves = {clave(c) for c in cursos}
    return [s for s in todas if clave(s.curso) in claves]


@router.get("", response_model=AuditSummaryResponse)
def get_audit_summary(
    session_id: Optional[UUID] = None,
    status_filter: Optional[ExerciseStatus] = Query(default=None, alias="status"),
    course: Optional[str] = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    teacher_id: UUID = Depends(require_teacher),
) -> AuditSummaryResponse:
    """Métricas, casos escalados, alumnos y trazas de los cursos del docente."""
    lista = _sesiones_del_docente(db, teacher_id, course)
    sesiones = {s.id: s for s in lista}
    ejercicios = [e for s in lista for e in s.ejercicios]
    intentos = [i for e in ejercicios for i in e.intentos]
    evals = [i.evaluacion for i in intentos if i.evaluacion is not None]

    solved = sum(e.estado == "SOLVED" for e in ejercicios)
    trazas_q = db.query(TrazaAuditoria).filter(TrazaAuditoria.session_id.in_(list(sesiones)))
    lats = [t.latencia_ms for t in trazas_q.all() if t.latencia_ms is not None]
    cats = Counter(
        e.categoria_error for e in evals if e.categoria_error and e.categoria_error != "NONE"
    )
    metrics = AuditMetrics(
        total_sessions=len(lista),
        total_attempts=len(intentos),
        solve_rate=round(solved / len(ejercicios), 4) if ejercicios else 0.0,
        average_score=round(sum(e.puntaje_total for e in evals) / len(evals), 2) if evals else 0.0,
        average_latency_ms=round(sum(lats) / len(lats), 2) if lats else 0.0,
        top_error_categories=dict(cats.most_common(5)),
        total_students=len({s.estudiante_id for s in lista}),
    )

    # --- Ejercicios escalados ---
    escalated_items = []
    for e in ejercicios:
        if e.estado != "ESCALATED" or (session_id and e.sesion_id != session_id):
            continue
        ultimo = max(e.intentos, key=lambda i: i.numero_intento, default=None)
        evaluacion = ultimo.evaluacion if ultimo else None
        sesion = sesiones[e.sesion_id]
        escalated_items.append(
            EscalatedExerciseItem(
                exercise_id=e.id,
                session_id=str(e.sesion_id),
                topic=e.tema,
                attempts_count=e.attempts_count,
                hints_given=e.hints_given,
                status=e.estado,
                student_name=sesion.estudiante.nombre_completo,
                course=sesion.curso,
                statement=e.enunciado,
                last_answer=ultimo.codigo_fuente if ultimo else None,
                last_diagnosis=evaluacion.diagnostico_error if evaluacion else None,
                last_score=evaluacion.puntaje_total if evaluacion else None,
            )
        )

    # --- Trazas filtrables ---
    q_tr = trazas_q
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
            student_name=sesiones[t.session_id].estudiante.nombre_completo,
            course=sesiones[t.session_id].curso,
        )
        for t in q_tr.order_by(TrazaAuditoria.timestamp.desc()).limit(200).all()
    ]

    return AuditSummaryResponse(
        metrics=metrics,
        escalated_exercises=escalated_items,
        traces=traces,
        students=_students_progress(lista),
    )


def _students_progress(lista: list[SesionAprendizaje]) -> list[StudentProgressItem]:
    """Una fila por estudiante: sus materias (de este docente), ejercicios y nota promedio."""
    por_alumno: dict[UUID, list[SesionAprendizaje]] = {}
    for s in lista:
        por_alumno.setdefault(s.estudiante_id, []).append(s)
    filas = []
    for sesiones in por_alumno.values():
        est = sesiones[0].estudiante
        ejercicios = [e for s in sesiones for e in s.ejercicios]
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
                courses=sorted({s.curso for s in sesiones}),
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