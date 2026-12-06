"""Progreso guardado de cada estudiante: sus materias, su chat y sus ejercicios."""

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.routes_sessions import _ERROR_RESPONSES, _error, to_public_schema
from src.db.database import get_db
from src.db.models import Estudiante, MensajeChat, SesionAprendizaje
from src.schemas.session import (
    ChatMessage,
    CourseProgress,
    DayActivity,
    ProgressSummary,
    ScorePoint,
    SessionHistory,
    TopicProgress,
)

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


LIMA = timezone(timedelta(hours=-5))
MAX_PUNTOS = 20


def _dia(momento: datetime) -> date:
    if momento.tzinfo is None:  # SQLite guarda sin zona: es UTC
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(LIMA).date()


def _racha(dias: set[date], hoy: date) -> int:
    """Días seguidos estudiando, contando hasta hoy (o hasta ayer si hoy aún no estudió)."""
    dia = hoy if hoy in dias else hoy - timedelta(days=1)
    racha = 0
    while dia in dias:
        racha += 1
        dia -= timedelta(days=1)
    return racha


@router.get(
    "/sessions/{session_id}/progress",
    response_model=ProgressSummary,
    responses={404: _ERROR_RESPONSES[404]},
)
def session_progress(session_id: UUID, db: Session = Depends(get_db)):
    """Notas, temas, racha y actividad de la semana del estudiante en esta materia."""
    sesion = db.get(SesionAprendizaje, session_id)
    if sesion is None:
        return _error(404, "SESSION_NOT_FOUND", f"La sesión {session_id} no existe.")
    ejercicios = sesion.ejercicios
    intentos = sorted((i for e in ejercicios for i in e.intentos), key=lambda i: i.fecha_envio)
    preguntas = db.scalars(
        select(MensajeChat).where(MensajeChat.sesion_id == sesion.id, MensajeChat.rol == "estudiante")
    ).all()

    puntos = [
        ScorePoint(score=i.evaluacion.puntaje_total, topic=i.ejercicio.tema, date=i.fecha_envio)
        for i in intentos
        if i.evaluacion is not None
    ]
    notas = [p.score for p in puntos]

    temas: dict[str, TopicProgress] = {}
    for e in ejercicios:
        t = temas.setdefault(e.tema, TopicProgress(topic=e.tema, exercises=0, solved=0))
        t.exercises += 1
        t.solved += e.estado == "SOLVED"
        for i in e.intentos:
            if i.evaluacion is not None:
                t.best_score = max(t.best_score or 0, i.evaluacion.puntaje_total)

    dias = {_dia(i.fecha_envio) for i in intentos} | {_dia(m.timestamp) for m in preguntas}
    dias |= {_dia(e.fecha_creacion) for e in ejercicios if e.fecha_creacion}
    hoy = datetime.now(LIMA).date()
    semana = [hoy - timedelta(days=d) for d in range(6, -1, -1)]

    return ProgressSummary(
        course=sesion.curso,
        current_difficulty=sesion.dificultad_actual,
        exercises=len(ejercicios),
        solved=sum(e.estado == "SOLVED" for e in ejercicios),
        reviewed=sum(e.estado == "REVIEWED_BY_TEACHER" for e in ejercicios),
        attempts=len(intentos),
        questions=len(preguntas),
        average_score=round(sum(notas) / len(notas), 1) if notas else None,
        best_score=max(notas) if notas else None,
        streak_days=_racha(dias, hoy),
        week=[DayActivity(date=d.isoformat(), active=d in dias) for d in semana],
        scores=puntos[-MAX_PUNTOS:],
        topics=sorted(temas.values(), key=lambda t: (-t.exercises, t.topic)),
    )
