"""Pruebas unitarias de los contratos Pydantic y validadores RN-03."""

import uuid
import pytest
from pydantic import ValidationError

from src.schemas import (
    CreateSessionRequest,
    DiagnosticsSchema,
    EvaluationSchema,
    ExerciseInternalSchema,
    ExercisePublicSchema,
    FeedbackSchema,
    RubricBreakdown,
    SampleCase,
)


def test_sample_case_alias_and_python_name() -> None:
    c1 = SampleCase(**{"in": "[2,1,3]", "out": "true"})
    c2 = SampleCase(in_="[1,2]", out="false")
    assert c1.in_ == "[2,1,3]"
    assert c2.model_dump(by_alias=True)["in"] == "[1,2]"


def test_exercise_public_hides_model_solution() -> None:
    internal = ExerciseInternalSchema(
        exercise_id="EX-TREE-01",
        topic="Arboles Binarios",
        difficulty="intermedio",
        statement="Validar si un arbol binario es un BST valido.",
        constraints=["N <= 10^5"],
        sample_cases=[SampleCase(in_="[2,1,3]", out="true")],
        key_concepts=["BST", "Inorden"],
        critical_cases=["Nodos duplicados"],
        model_solution="def is_bst(root): return True",
    )
    public = ExercisePublicSchema(
        exercise_id=internal.exercise_id,
        session_id=uuid.uuid4(),
        topic=internal.topic,
        difficulty=internal.difficulty,
        statement=internal.statement,
        constraints=internal.constraints,
        sample_cases=internal.sample_cases,
        status="ACTIVE",
        hints_given=0,
        attempts_count=0,
    )
    dumped = public.model_dump()
    assert "model_solution" not in dumped
    assert "critical_cases" not in dumped


def test_evaluation_schema_valid_pass_and_fail() -> None:
    ev_pass = EvaluationSchema(
        is_correct=True,
        score=85.0,
        rubric=RubricBreakdown(accuracy=45.0, reasoning=25.0, clarity=15.0),
        syntax_valid=True,
        diagnostics=DiagnosticsSchema(summary="Solucion correcta.", failed_edge_cases=[]),
        detected_complexity="O(N)",
        error_category="NONE",
    )
    assert ev_pass.score == 85.0

    ev_fail = EvaluationSchema(
        is_correct=False,
        score=60.0,
        rubric=RubricBreakdown(accuracy=30.0, reasoning=18.0, clarity=12.0),
        syntax_valid=True,
        diagnostics=DiagnosticsSchema(
            summary="Falla en nodos duplicados.",
            failed_edge_cases=["Nodos duplicados"],
        ),
        detected_complexity="O(N^2)",
        error_category="LOGIC_BOUNDARY",
    )
    assert ev_fail.is_correct is False


def test_evaluation_schema_rejects_inconsistent_rn03() -> None:
    # Suma incorrecta
    with pytest.raises(ValidationError):
        EvaluationSchema(
            is_correct=True,
            score=99.0,
            rubric=RubricBreakdown(accuracy=40.0, reasoning=20.0, clarity=15.0),
            syntax_valid=True,
            diagnostics=DiagnosticsSchema(summary="Ok.", failed_edge_cases=[]),
            detected_complexity="O(N)",
            error_category="NONE",
        )

    # is_correct=True pero score < 70
    with pytest.raises(ValidationError):
        EvaluationSchema(
            is_correct=True,
            score=65.0,
            rubric=RubricBreakdown(accuracy=35.0, reasoning=15.0, clarity=15.0),
            syntax_valid=True,
            diagnostics=DiagnosticsSchema(summary="Bajo.", failed_edge_cases=[]),
            detected_complexity="O(N)",
            error_category="NONE",
        )

    # is_correct=False pero error_category="NONE"
    with pytest.raises(ValidationError):
        EvaluationSchema(
            is_correct=False,
            score=50.0,
            rubric=RubricBreakdown(accuracy=20.0, reasoning=15.0, clarity=15.0),
            syntax_valid=True,
            diagnostics=DiagnosticsSchema(summary="Error.", failed_edge_cases=["Vacio"]),
            detected_complexity="O(N)",
            error_category="NONE",
        )


def test_create_session_default_difficulty() -> None:
    req = CreateSessionRequest(
        student_name="Rodrigo Nunez", student_email="rodrigo@urp.edu.pe"
    )
    assert req.initial_difficulty == "basico"


def test_feedback_schema_valid() -> None:
    fb = FeedbackSchema(
        hint_level=1,
        socratic_question="Que propiedad cumple todo subarbol izquierdo en un BST?",
        pedagogical_tip="Revisa la definicion de orden estricto en cada nodo.",
        recommended_readings=["Propiedad de BST"],
    )
    assert fb.hint_level == 1
