
from typing import TypedDict, Optional, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver


class EduAgentState(TypedDict):
    session_id: str
    exercise_id: Optional[str]
    action: Literal["GENERATE", "EVALUATE", "HINT"]
    topic: Optional[str]
    difficulty: Literal["basico", "intermedio", "avanzado"]
    exercise_internal: Optional[dict]
    hints_given: int
    attempts_count: int
    exercise_status: Literal[
        "ACTIVE",
        "SOLVED",
        "ESCALATED",
        "REVIEWED_BY_TEACHER"
    ]
    student_code: Optional[str]
    guard_passed: bool
    guard_reason: Optional[str]
    evaluation: Optional[dict]
    feedback: Optional[dict]
    escalated_to_teacher: bool
    error_code: Optional[str]
    error_message: Optional[str]
def build_graph(
    input_guard_fn,
    generator_fn,
    verifier_fn,
    tutor_fn,
    output_guard_fn,
    checkpointer=None,
):
    def input_guard(state):
        clean = {
            "error_code": None,
            "error_message": None,
            "evaluation": None,
            "feedback": None,
            "guard_reason": None,
        }

        return {
            **clean,
            **input_guard_fn({**state, **clean}),
        }

    def generador(state):
        return generator_fn(state)

    def verificador(state):
        result = verifier_fn(state)
        return {
            **result,
            "attempts_count": state["attempts_count"] + 1,
        }

    def tutor(state):
        safe_state = dict(state)
        exercise = dict(state.get("exercise_internal") or {})
        exercise.pop("model_solution", None)
        exercise.pop("critical_cases", None)
        safe_state["exercise_internal"] = exercise

        safe_state["hints_given"] = state["hints_given"] + 1

        result = tutor_fn(safe_state)

        return {
            **result,
            "hints_given": safe_state["hints_given"],
        }

    def output_guard(state):
        return output_guard_fn(state)

    def mark_solved(state):
        levels = ["basico", "intermedio", "avanzado"]
        difficulty = state["difficulty"]

        if (
            state["evaluation"]["score"] >= 80
            and state["attempts_count"] <= 2
        ):
            index = levels.index(difficulty)
            difficulty = levels[min(index + 1, 2)]

        return {
            "exercise_status": "SOLVED",
            "difficulty": difficulty,
        }

    def escalate_to_teacher(state):
        levels = ["basico", "intermedio", "avanzado"]
        index = levels.index(state["difficulty"])

        return {
            "exercise_status": "ESCALATED",
            "escalated_to_teacher": True,
            "difficulty": levels[max(index - 1, 0)],
        }

    def abort_security(state):
        return {
            "error_code": "SECURITY_ERROR",
            "error_message": state.get("guard_reason")
            or "Entrada no permitida",
        }

    def hint_limit_reached(state):
        return {
            "error_code": "HINT_LIMIT",
            "error_message": "Limite de pistas alcanzado",
        }

    def route_after_input_guard(state):
        if not state["guard_passed"]:
            return "abort_security"

        if state["action"] == "GENERATE":
            return "generador"

        if state["action"] == "EVALUATE":
            return "verificador"

        if state["hints_given"] < 3:
            return "tutor"

        return "hint_limit_reached"

    def route_after_verifier(state):
        if state["evaluation"]["is_correct"]:
            return "mark_solved"

        if state["attempts_count"] >= 3:
            return "escalate_to_teacher"

        if state["hints_given"] < 3:
            return "tutor"

        return END

    graph = StateGraph(EduAgentState)

    graph.add_node("input_guard", input_guard)
    graph.add_node("generador", generador)
    graph.add_node("verificador", verificador)
    graph.add_node("tutor", tutor)
    graph.add_node("output_guard", output_guard)
    graph.add_node("mark_solved", mark_solved)
    graph.add_node("escalate_to_teacher", escalate_to_teacher)
    graph.add_node("abort_security", abort_security)
    graph.add_node("hint_limit_reached", hint_limit_reached)

    graph.add_edge(START, "input_guard")

    graph.add_conditional_edges(
        "input_guard",
        route_after_input_guard,
        {
            "abort_security": "abort_security",
            "generador": "generador",
            "verificador": "verificador",
            "tutor": "tutor",
            "hint_limit_reached": "hint_limit_reached",
        },
    )

    graph.add_conditional_edges(
        "verificador",
        route_after_verifier,
        {
            "mark_solved": "mark_solved",
            "escalate_to_teacher": "escalate_to_teacher",
            "tutor": "tutor",
            END: END,
        },
    )

    graph.add_edge("tutor", "output_guard")
    graph.add_edge("output_guard", END)
    graph.add_edge("generador", END)
    graph.add_edge("mark_solved", END)
    graph.add_edge("escalate_to_teacher", END)
    graph.add_edge("abort_security", END)
    graph.add_edge("hint_limit_reached", END)

    return graph.compile(checkpointer=checkpointer)

def create_persistent_graph(
    connection,
    input_guard_fn,
    generator_fn,
    verifier_fn,
    tutor_fn,
    output_guard_fn,
):
    checkpointer = SqliteSaver(connection)

    return build_graph(
        input_guard_fn,
        generator_fn,
        verifier_fn,
        tutor_fn,
        output_guard_fn,
        checkpointer=checkpointer,
    )
