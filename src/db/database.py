"""Configuración del motor SQLAlchemy y gestión de sesiones de base de datos."""

from collections.abc import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.config import get_settings

settings = get_settings()

connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Clase base declarativa para los modelos ORM."""


def get_db() -> Generator[Session, None, None]:
    """Dependencia FastAPI que entrega una sesión de BD por solicitud."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Crea las tablas definidas en Base.metadata si no existen."""
    import src.db.models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    _add_missing_columns()


def _add_missing_columns() -> None:
    """Agrega a una base ya creada las columnas nuevas (create_all no altera tablas)."""
    columnas = {c["name"] for c in inspect(engine).get_columns("ejercicios")}
    if "fecha_creacion" not in columnas:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE ejercicios ADD COLUMN fecha_creacion DATETIME"))
    columnas = {c["name"] for c in inspect(engine).get_columns("docentes")}
    if "cursos" not in columnas:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE docentes ADD COLUMN cursos JSON NOT NULL DEFAULT '[]'"))
