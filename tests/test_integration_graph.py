
import sqlite3

from src.graph import create_persistent_graph


# Agentes simulados para pruebas independientes

def mock_input_guard(state):
    return {"guard_passed": True}


def mock_generator(state):
    return {}


def mock_verifier(state):
    correct = state["student_code"] == "correcto"

    return {
        "evaluation": {
            "is_correct": correct,
            "score": 90 if correct else 30,
        }
    }


def mock_tutor(state):
    return {
        "feedback": {
            "hint": "Revisa la logica del ejercicio."
        }
    }


def mock_output_guard(state):
    return {}


def create_graph(connection):
    return create_persistent_graph(
        connection,
        mock_input_guard,
        mock_generator,
        mock_verifier,
        mock_tutor,
        mock_output_guard,
    )


def initial_state():
    return {
        "session_id": "session-test",
        "exercise_id": "exercise-test",
        "action": "EVALUATE",
        "topic": "Python",
        "difficulty": "intermedio",
        "exercise_internal": {},
        "hints_given": 0,
        "attempts_count": 0,
        "exercise_status": "ACTIVE",
        "student_code": "incorrecto",
        "guard_passed": False,
        "guard_reason": None,
        "evaluation": None,
        "feedback": None,
        "escalated_to_teacher": False,
        "error_code": None,
        "error_message": None,
    }


def test_correct_attempt():
    with sqlite3.connect(
        ":memory:", check_same_thread=False
    ) as conn:
        graph = create_graph(conn)
        state = initial_state()
        state["student_code"] = "correcto"

        config = {
            "configurable": {"thread_id": "session-test"}
        }

        result = graph.invoke(state, config)

        assert result["exercise_status"] == "SOLVED"
        assert result["attempts_count"] == 1
        assert result["difficulty"] == "avanzado"


def test_incorrect_attempt():
    with sqlite3.connect(
        ":memory:", check_same_thread=False
    ) as conn:
        graph = create_graph(conn)

        config = {
            "configurable": {"thread_id": "session-test"}
        }

        result = graph.invoke(initial_state(), config)

        assert result["attempts_count"] == 1
        assert result["hints_given"] == 1
        assert result["exercise_status"] == "ACTIVE"


def test_three_failed_attempts():
    with sqlite3.connect(
        ":memory:", check_same_thread=False
    ) as conn:
        graph = create_graph(conn)

        config = {
            "configurable": {"thread_id": "session-test"}
        }

        graph.invoke(initial_state(), config)

        for _ in range(2):
            result = graph.invoke(
                {
                    "action": "EVALUATE",
                    "student_code": "incorrecto",
                },
                config,
            )

        assert result["attempts_count"] == 3
        assert result["exercise_status"] == "ESCALATED"
        assert result["escalated_to_teacher"] is True
        assert result["difficulty"] == "basico"


def test_hint_limit():
    with sqlite3.connect(
        ":memory:", check_same_thread=False
    ) as conn:
        graph = create_graph(conn)
        state = initial_state()
        state["action"] = "HINT"

        config = {
            "configurable": {"thread_id": "session-test"}
        }

        graph.invoke(state, config)

        for _ in range(2):
            result = graph.invoke(
                {"action": "HINT"}, config
            )

        assert result["hints_given"] == 3
        assert result["attempts_count"] == 0

        result = graph.invoke(
            {"action": "HINT"}, config
        )

        assert result["error_code"] == "HINT_LIMIT"
        assert result["hints_given"] == 3


def test_persistence(tmp_path):
    db_path = tmp_path / "checkpoints.db"

    config = {
        "configurable": {"thread_id": "session-test"}
    }

    conn = sqlite3.connect(
        str(db_path), check_same_thread=False
    )
    graph = create_graph(conn)
    graph.invoke(initial_state(), config)
    conn.close()

    conn = sqlite3.connect(
        str(db_path), check_same_thread=False
    )
    graph = create_graph(conn)

    saved = graph.get_state(config).values

    assert saved["attempts_count"] == 1
    assert saved["hints_given"] == 1

    conn.close()

import asyncio
import pytest

from types import SimpleNamespace
from pydantic import BaseModel
from src.config import Settings
from src.providers.gemini import GeminiProvider


class ConcurrentResponse(BaseModel):
    answer: int


class FakeConcurrentModels:

    def generate_content(self, model, contents, config):
        if model == "gemini-2.5-flash":
            if int(contents) % 5 == 0:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")

        return SimpleNamespace(
            text='{"answer": 42}',
            usage_metadata=SimpleNamespace(
                prompt_token_count=10,
                candidates_token_count=5,
            ),
        )


@pytest.mark.asyncio
async def test_30_concurrent_requests():

    settings = Settings(
        gemini_api_key="test-key",
        primary_model="gemini-2.5-flash",
        fallback_model="gemini-2.5-flash-lite",
        max_concurrent_llm=5,
    )

    fake_client = SimpleNamespace(
        models=FakeConcurrentModels()
    )

    provider = GeminiProvider(
        settings=settings,
        client=fake_client,
    )

    async def send_request(i):
        return await provider.generate_structured(
            system_prompt="Prueba de concurrencia",
            user_prompt=str(i),
            response_schema=ConcurrentResponse,
        )

    results = await asyncio.gather(
        *(send_request(i) for i in range(30)),
        return_exceptions=True,
    )

    successful = [
        r for r in results
        if not isinstance(r, BaseException)
    ]

    fallback_count = sum(
        r.used_fallback for r in successful
    )

    success_rate = len(successful) / 30 * 100

    print(f"\nSolicitudes totales: 30")
    print(f"Solicitudes exitosas: {len(successful)}")
    print(f"Solicitudes fallidas: {30 - len(successful)}")
    print(f"Uso de modelo respaldo: {fallback_count}")
    print(f"Tasa de exito: {success_rate:.2f}%")

    assert success_rate >= 98
    assert fallback_count == 6
    assert all(r.parsed.answer == 42 for r in successful)