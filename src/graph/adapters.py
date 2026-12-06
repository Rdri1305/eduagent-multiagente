import asyncio

from src.schemas.evaluation import VerifierInput
from src.schemas.exercise import GeneratorInput
from src.schemas.feedback import TutorInput


def generate_node(provider, state, calls):
    from src.agents.generador import generate_exercise

    data = GeneratorInput(
        course=state.get("course") or "Estructuras de Datos",
        topic=state["topic"],
        difficulty=state["difficulty"],
    )

    result = asyncio.run(
        generate_exercise(provider, data)
    )
    calls.append(("generador", result))

    return {
        "exercise_internal": result.parsed.model_dump(),
        "exercise_id": result.parsed.exercise_id,
    }


def verify_node(provider, state, calls, image=None):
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
        verify_submission(provider, data, image=image)
    )
    calls.append(("verificador", result))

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


def input_guard_node(state):
    from src.agents.guards import input_guard

    passed, reason = input_guard(
        state["action"],
        state.get("student_code"),
        state.get("topic"),
    )
    return {
        "guard_passed": passed,
        "guard_reason": reason,
    }


def tutor_node(provider, state, calls):
    from src.agents.tutor import generate_hint

    data = build_tutor_input(state)
    result = asyncio.run(generate_hint(provider, data))
    calls.append(("tutor", result))
    return {"feedback": result.parsed.model_dump()}


def output_guard_node(state):
    from src.agents.guards import output_guard
    from src.schemas.feedback import FeedbackSchema

    feedback = state.get("feedback")
    if not feedback:
        return {}

    exercise = state.get("exercise_internal") or {}
    fb_schema = FeedbackSchema.model_validate(feedback)
    safe_fb, _ = output_guard(
        fb_schema,
        exercise.get("model_solution", ""),
        exercise.get("key_concepts") or [],
    )
    return {"feedback": safe_fb.model_dump()}


def build_graph_agents(provider, image=None):
    # "calls" junta las llamadas a la IA de esta ejecución para registrarlas en TrazaAuditoria
    calls = []
    return {
        "input_guard": input_guard_node,
        "generator": lambda state: generate_node(provider, state, calls),
        "verifier": lambda state: verify_node(provider, state, calls, image),
        "tutor": lambda state: tutor_node(provider, state, calls),
        "output_guard": output_guard_node,
        "calls": calls,
    }