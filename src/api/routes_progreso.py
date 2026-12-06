"""Progreso guardado de cada estudiante: sus materias, su chat y sus ejercicios."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.routes_sessions import _ERROR_RESPONSES, _error, to_public_schema
from src.db.database import get_db
from src.db.models import Estudiante, MensajeChat, SesionAprendizaje
from src.schemas.session import ChatMessage, CourseProgress, SessionHistory

router = APIRouter(tags=["Sessions"])

MAX_MESSAGES = 100


@router.get(
    "/students/{student_id}/courses",
    response_model=list[CourseProgress],
    responses={404: _ERROR_RESPONSES[404]},
)
def list_courses(student_id: UUID, db: Session = Depends(get_db)):
    """Materias que el estudiante ya empezó, de la más reciente a la más antigua."""
    estudiante = db.get(Estudiante, student_id)
    if estudiante is None:
        return _error(404, "STUDENT_NOT_FOUND", f"El estudiante {student_id} no existe.")
    cursos = []
    for s in sorted(estudiante.sesiones, key=lambda s: s.fecha_inicio, reverse=True):
        cursos.append(
            CourseProgress(
                session_id=s.id,
                course=s.curso,
                current_difficulty=s.dificultad_actual,
                started_at=s.fecha_inicio,
                exercises=len(s.ejercicios),
                solved=sum(e.estado == "SOLVED" for e in s.ejercicios),
                last_topic=s.ejercicios[-1].tema if s.ejercicios else None,
            )
        )
    return cursos


@router.get(
    "/sessions/{session_id}/history",
    response_model=SessionHistory,
    responses={404: _ERROR_RESPONSES[404]},
)
def session_history(session_id: UUID, db: Session = Depends(get_db)):
    """Conversación y ejercicios de una materia, para seguir donde se quedó."""
    sesion = db.get(SesionAprendizaje, session_id)
    if sesion is None:
        return _error(404, "SESSION_NOT_FOUND", f"La sesión {session_id} no existe.")
    recientes = db.scalars(
        select(MensajeChat)
        .where(MensajeChat.sesion_id == sesion.id)
        .order_by(MensajeChat.id.desc())
        .limit(MAX_MESSAGES)
    ).all()
    return SessionHistory(
        messages=[ChatMessage(role=m.rol, content=m.contenido) for m in reversed(recientes)],
        exercises=[to_public_schema(e) for e in sesion.ejercicios],
    )
