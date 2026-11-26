"""Configuración del motor SQLAlchemy y gestión de sesiones de base de datos."""

from collections.abc import Generator
from sqlalchemy import create_engine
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
