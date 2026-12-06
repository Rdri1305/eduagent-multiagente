"""Fixtures compartidos: SQLite en memoria y cliente con un LLMProvider falso."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.agents import guards
from src.api.deps import get_llm_provider
from src.api.teacher_auth import require_teacher
from src.db.database import Base, get_db
from src.main import app
from src.providers.base import LLMProvider

TEST_TEACHER_ID = uuid.UUID("00000000-0000-0000-0000-0000000000aa")


@pytest.fixture
def db_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autocommit=False, autoflush=False)
    engine.dispose()


@pytest.fixture
def make_client(db_session_factory, monkeypatch):
    # Aunque haya GROQ_API_KEY en .env, las pruebas no salen a internet.
    monkeypatch.setattr(guards, "classify_prompt_injection_groq", lambda *a, **k: (True, None))

    def _make(provider: LLMProvider) -> TestClient:
        def _get_db():
            db = db_session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _get_db
        app.dependency_overrides[get_llm_provider] = lambda: provider
        app.dependency_overrides[require_teacher] = lambda: TEST_TEACHER_ID
        return TestClient(app)

    yield _make
    app.dependency_overrides.clear()
