"""Capa de persistencia SQLAlchemy (SQLite en MVP, migrable a PostgreSQL)."""

from src.db.database import Base, SessionLocal, engine, get_db, init_db
from src.db.models import (
    Docente,
    Ejercicio,
    Estudiante,
    EvaluacionAnalitica,
    FeedbackPedagogico,
    IntentoEntrega,
    SesionAprendizaje,
    TrazaAuditoria,
)

__all__ = [
    "Base",
    "engine",
    "SessionLocal",
    "get_db",
    "init_db",
    "Estudiante",
    "Docente",
    "SesionAprendizaje",
    "Ejercicio",
    "IntentoEntrega",
    "EvaluacionAnalitica",
    "FeedbackPedagogico",
    "TrazaAuditoria",
]
