"""Pruebas unitarias de los modelos SQLAlchemy en SQLite en memoria."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.database import Base
from src.db.models import (
    Ejercicio,
    Estudiante,
    EvaluacionAnalitica,
    IntentoEntrega,
    SesionAprendizaje,
    TrazaAuditoria,
)


def test_sqlite_models_crud() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        student = Estudiante(
            nombre_completo="Pedro Sandival",
            correo_institucional="pedro@urp.edu.pe",
            nivel_habilidad="basico",
        )
        db.add(student)
        db.flush()

        session = SesionAprendizaje(estudiante_id=student.id)
        db.add(session)
        db.flush()

        exercise = Ejercicio(
            id="EX-TREE-01",
            sesion_id=session.id,
            tema="Arboles Binarios",
            dificultad="basico",
            enunciado="Recorrer en inorden un arbol binario.",
            restricciones=["N <= 10^4"],
            sample_cases=[{"in": "[1,null,2]", "out": "[1,2]"}],
            key_concepts=["Recursion", "Inorden"],
            critical_cases=["Arbol vacio"],
            solucion_modelo="def inorder(r): ...",
        )
        db.add(exercise)
        db.flush()

        attempt = IntentoEntrega(
            ejercicio_id=exercise.id,
            numero_intento=1,
            codigo_fuente="def inorder(r): pass",
        )
        db.add(attempt)
        db.flush()

        evaluation = EvaluacionAnalitica(
            intento_id=attempt.id,
            puntaje_total=40.0,
            rubrica_accuracy=15.0,
            rubrica_reasoning=15.0,
            rubrica_clarity=10.0,
            es_correcto=False,
            syntax_valid=True,
            diagnostico_error="Funcion vacia.",
            failed_edge_cases=["Caso base"],
            complejidad_detectada="O(1)",
            categoria_error="INCOMPLETE_SOLUTION",
        )
        trace = TrazaAuditoria(
            session_id=session.id,
            step_id="step-1",
            agente="verificador",
            modelo_usado="gemini-2.5-flash",
            latencia_ms=320,
            estado="SUCCESS",
        )
        db.add_all([evaluation, trace])
        db.commit()

        saved = db.get(Ejercicio, "EX-TREE-01")
        assert saved is not None
        assert len(saved.intentos) == 1
        assert saved.intentos[0].evaluacion.puntaje_total == 40.0
