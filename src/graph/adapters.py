import asyncio

from src.schemas.evaluation import VerifierInput
from src.schemas.exercise import GeneratorInput
from src.schemas.feedback import TutorInput


def generate_node(provider, state):
    from src.agents.generador import generate_exercise

    data = GeneratorInput(
        course="Estructuras de Datos",
        topic=state["topic"],
        difficulty=state["difficulty"],
    )

    result = asyncio.run(
        generate_exercise(provider, data)
    )

    return {
        "exercise_internal": result.parsed.model_dump(),
        "exercise_id": result.parsed.exercise_id,
    }


def verify_node(provider, state):
    from src.agents.verificador import verify_submission

    exercise = state["exercise_internal"]

    data = VerifierInput(
        statement=exercise["statement"],
        constraints=exercise["constraints"],
        critical_cases=exercise["critical_cases"],
        model_solution=exercise["model_solution"],
        student_code=state["student_code"],
    )

    result = asyncio.run(
        verify_submission(provider, data)
    )

    return {
        "evaluation": result.parsed.model_dump()
    }


def build_tutor_input(state):
    exercise = state["exercise_internal"]
    evaluation = state.get("evaluation") or {}
    diagnostics = evaluation.get("diagnostics") or {}

    return TutorInput(
        statement=exercise["statement"],
        key_concepts=exercise["key_concepts"],
        hint_level=state["hints_given"],
        diagnostics_summary=diagnostics.get("summary"),
        failed_edge_cases=diagnostics.get(
            "failed_edge_cases", []
        ),
        error_category=evaluation.get("error_category"),
        student_code=state.get("student_code"),
    )