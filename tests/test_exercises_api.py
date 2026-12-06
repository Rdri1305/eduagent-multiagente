
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.database import Base, get_db
from src.db.models import (
    Estudiante,
    SesionAprendizaje,
    Ejercicio,
    IntentoEntrega,
    EvaluacionAnalitica,
    FeedbackPedagogico,
    TrazaAuditoria,
)

from src.api import routes_exercises
from src.graph import service


def mock_verifier(state):
    return {
        "evaluation": {
            "is_correct": False,
            "score": 40,
            "rubric": {
                "accuracy": 20,
                "reasoning": 10,
                "clarity": 10,
            },
            "syntax_valid": True,
            "diagnostics": {
                "summary": "Error de logica detectado",
                "failed_edge_cases": ["Lista vacia"],
            },
            "detected_complexity": "O(n)",
            "error_category": "LOGIC_BOUNDARY",
        }
    }


def mock_tutor(state):
    return {
        "feedback": {
            "hint_level": state["hints_given"],
            "socratic_question":
                "Que ocurre si la lista esta vacia?",
            "pedagogical_tip":
                "Revisa las condiciones iniciales.",
            "recommended_readings": ["Listas"],
        }
    }


@pytest.fixture
def api(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)

    with TestingSession() as db:
        student = Estudiante(
            nombre_completo="Estudiante Prueba",
            correo_institucional="prueba@test.com",
        )

        db.add(student)
        db.flush()

        session = SesionAprendizaje(
            estudiante_id=student.id,
            dificultad_actual="intermedio",
        )

        db.add(session)
        db.flush()

        exercise = Ejercicio(
            id="EX-TEST",
            sesion_id=session.id,
            tema="Listas",
            dificultad="intermedio",
            enunciado="Recorrer una lista.",
            restricciones=["Usar Python"],
            sample_cases=[],
            key_concepts=["Listas"],
            critical_cases=["Lista vacia"],
            solucion_modelo="print([])",
        )

        db.add(exercise)
        db.commit()

    def override_db():
        with TestingSession() as db:
            yield db

    agents = {
        "input_guard": lambda s: {
            "guard_passed": True
        },
        "generator": lambda s: {},
        "verifier": mock_verifier,
        "tutor": mock_tutor,
        "output_guard": lambda s: {},
    }

    monkeypatch.setattr(
        routes_exercises,
        "get_graph_agents",
        lambda image=None: {**agents, "image": image},
    )

    monkeypatch.setattr(
        service,
        "CHECKPOINT_PATH",
        tmp_path / "checkpoints.db",
    )

    app = FastAPI()
    app.include_router(routes_exercises.router)
    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as client:
        yield client, TestingSession

    engine.dispose()


def test_exercise_not_found(api):
    client, _ = api

    response = client.post(
        "/exercises/NO-EXISTE/hints"
    )

    assert response.status_code == 404


def test_attempt_saved(api):
    client, session_factory = api

    response = client.post(
        "/exercises/EX-TEST/attempts",
        json={"source_code": "print(1)"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["attempt_number"] == 1

    with session_factory() as db:
        assert db.query(IntentoEntrega).count() == 1
        assert db.query(EvaluacionAnalitica).count() == 1
        assert db.query(FeedbackPedagogico).count() == 1


def test_hint_saved(api):
    client, session_factory = api

    response = client.post(
        "/exercises/EX-TEST/hints"
    )

    assert response.status_code == 200, response.text
    assert response.json()["hints_given"] == 1

    with session_factory() as db:
        exercise = db.get(Ejercicio, "EX-TEST")

        assert exercise.attempts_count == 0
        assert exercise.hints_given == 1
        assert db.query(FeedbackPedagogico).count() == 1


def test_hint_limit(api):
    client, _ = api

    for _ in range(3):
        response = client.post(
            "/exercises/EX-TEST/hints"
        )
        assert response.status_code == 200

    response = client.post(
        "/exercises/EX-TEST/hints"
    )

    assert response.status_code == 409


def test_escalation(api):
    client, _ = api

    for _ in range(3):
        response = client.post(
            "/exercises/EX-TEST/attempts",
            json={"source_code": "print(1)"},
        )
        assert response.status_code == 200, response.text

    assert response.json()["exercise_status"] == "ESCALATED"
    assert response.json()["escalated_to_teacher"] is True

    response = client.post(
        "/exercises/EX-TEST/attempts",
        json={"source_code": "print(1)"},
    )

    assert response.status_code == 409


def test_audit_saved(api):
    client, session_factory = api

    response = client.post(
        "/exercises/EX-TEST/hints"
    )

    assert response.status_code == 200, response.text

    with session_factory() as db:
        trace = db.query(TrazaAuditoria).one()

        assert trace.agente == "orquestador"
        assert trace.estado == "SUCCESS"
        assert trace.latencia_ms >= 0
        assert trace.detalle == "Accion: HINT"


FOTO = "data:image/jpeg;base64,/9j/4AAQ"


def test_attempt_with_photo_only(api, monkeypatch):
    client, session_factory = api
    recibido = {}
    original = routes_exercises.get_graph_agents

    def con_foto(image=None):
        recibido["image"] = image
        return original(image=image)

    monkeypatch.setattr(routes_exercises, "get_graph_agents", con_foto)
    response = client.post("/exercises/EX-TEST/attempts", json={"image": FOTO})

    assert response.status_code == 200, response.text
    assert recibido["image"] == FOTO
    with session_factory() as db:
        # La foto no se guarda; queda una nota en su lugar
        assert "foto" in db.query(IntentoEntrega).one().codigo_fuente


def test_attempt_needs_text_or_photo(api):
    client, _ = api
    assert client.post("/exercises/EX-TEST/attempts", json={"source_code": "  "}).status_code == 422
    assert client.post(
        "/exercises/EX-TEST/attempts", json={"image": "data:text/html;base64,AAAA"}
    ).status_code == 422
