import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.db.database import Base, get_db
from src.db.models import (
    Ejercicio,
    EvaluacionAnalitica,
    Estudiante,
    IntentoEntrega,
    SesionAprendizaje,
    TrazaAuditoria,
)
from src.api.teacher_auth import require_teacher
from src.main import app

TEACHER_BODY = {"teacher_id": str(uuid.uuid4()), "teacher_note": "Revisado por el docente"}


@pytest.fixture()
def ctx():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    Local = sessionmaker(bind=eng)

    def override():
        db = Local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[require_teacher] = lambda: uuid.UUID(TEACHER_BODY["teacher_id"])
    yield TestClient(app), Local
    app.dependency_overrides.clear()


def _seed_exercise(db, ex_id, estado):
    est = db.query(Estudiante).first()
    if est is None:
        est = Estudiante(nombre_completo="Ana Test", correo_institucional="ana@urp.edu.pe")
        db.add(est)
        db.flush()
    ses = db.query(SesionAprendizaje).first()
    if ses is None:
        ses = SesionAprendizaje(estudiante_id=est.id)
        db.add(ses)
        db.flush()
    ex = Ejercicio(
        id=ex_id, sesion_id=ses.id, tema="Arboles Binarios", dificultad="basico",
        enunciado="Calcula la altura", restricciones=["n <= 1000"], sample_cases=[],
        key_concepts=["recursion"], critical_cases=["arbol vacio"],
        solucion_modelo="def h(r): ...", estado=estado, attempts_count=3, hints_given=2,
    )
    db.add(ex)
    db.commit()
    return ses


def test_audit_vacio(ctx):
    client, _ = ctx
    r = client.get("/api/v1/audit")
    assert r.status_code == 200
    body = r.json()
    assert body["metrics"]["total_sessions"] == 0
    assert body["escalated_exercises"] == [] and body["traces"] == []


def test_resolve_404(ctx):
    client, _ = ctx
    r = client.post("/api/v1/audit/escalations/no-existe/resolve", json=TEACHER_BODY)
    assert r.status_code == 404


def test_resolve_409_si_no_esta_escalado(ctx):
    client, Local = ctx
    with Local() as db:
        _seed_exercise(db, "ex-activo", "ACTIVE")
    r = client.post("/api/v1/audit/escalations/ex-activo/resolve", json=TEACHER_BODY)
    assert r.status_code == 409


def test_resolve_200_marca_revisado_y_guarda_nota(ctx):
    client, Local = ctx
    with Local() as db:
        _seed_exercise(db, "ex-esc", "ESCALATED")
    r = client.post("/api/v1/audit/escalations/ex-esc/resolve", json=TEACHER_BODY)
    assert r.status_code == 200
    assert r.json()["status"] == "REVIEWED_BY_TEACHER"
    with Local() as db:
        ex = db.get(Ejercicio, "ex-esc")
        assert ex.estado == "REVIEWED_BY_TEACHER"
        assert ex.nota_docente == TEACHER_BODY["teacher_note"]
    # ya resuelto: segundo intento -> 409
    assert client.post(
        "/api/v1/audit/escalations/ex-esc/resolve", json=TEACHER_BODY
    ).status_code == 409


def test_resolve_422_nota_muy_corta(ctx):
    client, _ = ctx
    bad = {"teacher_id": str(uuid.uuid4()), "teacher_note": "ok"}
    assert client.post("/api/v1/audit/escalations/x/resolve", json=bad).status_code == 422


def test_audit_metricas_escalados_y_filtro_por_sesion(ctx):
    client, Local = ctx
    with Local() as db:
        ses = _seed_exercise(db, "ex-esc", "ESCALATED")
        _seed_exercise(db, "ex-ok", "SOLVED")
        sid = ses.id
        intento = IntentoEntrega(
            ejercicio_id="ex-esc", numero_intento=1, codigo_fuente="def h(): pass"
        )
        db.add(intento)
        db.flush()
        db.add(EvaluacionAnalitica(
            intento_id=intento.id, puntaje_total=60.0, rubrica_accuracy=30,
            rubrica_reasoning=20, rubrica_clarity=10, es_correcto=False,
            syntax_valid=True, diagnostico_error="Falla caso borde",
            failed_edge_cases=["arbol vacio"], complejidad_detectada="O(n)",
            categoria_error="LOGIC_BOUNDARY",
        ))
        db.add(TrazaAuditoria(
            session_id=sid, step_id="s1", agente="verificador",
            modelo_usado="gemini-2.5-flash", latencia_ms=1200, estado="SUCCESS",
        ))
        db.commit()

    body = client.get("/api/v1/audit").json()
    m = body["metrics"]
    assert m["total_sessions"] == 1 and m["total_attempts"] == 1
    assert m["solve_rate"] == 0.5
    assert m["average_score"] == 60.0
    assert m["average_latency_ms"] == 1200.0
    assert m["top_error_categories"] == {"LOGIC_BOUNDARY": 1}
    assert [e["exercise_id"] for e in body["escalated_exercises"]] == ["ex-esc"]
    assert body["traces"][0]["agent"] == "verificador"

    # filtro por session_id existente y por uno inexistente
    assert len(client.get(f"/api/v1/audit?session_id={sid}").json()["traces"]) == 1
    otro = client.get(f"/api/v1/audit?session_id={uuid.uuid4()}").json()
    assert otro["traces"] == [] and otro["escalated_exercises"] == []

def test_panel_muestra_quien_necesita_ayuda_y_el_avance_por_alumno(ctx):
    client, Local = ctx
    with Local() as db:
        _seed_exercise(db, "ex-ayuda", "ESCALATED")
    body = client.get("/api/v1/audit").json()
    caso = body["escalated_exercises"][0]
    assert caso["student_name"] == "Ana Test"
    assert caso["statement"] == "Calcula la altura"
    assert body["metrics"]["total_students"] == 1
    alumno = body["students"][0]
    assert (alumno["name"], alumno["exercises"], alumno["escalated"]) == ("Ana Test", 1, 1)
