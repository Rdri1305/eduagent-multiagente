"""Cada subagente deja su traza con el modelo usado, latencia y tokens."""

import uuid

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from src.db.database import Base
from src.db.models import Ejercicio, TrazaAuditoria
from src.graph.adapters import build_graph_agents
from src.graph.audit import register_execution
from src.providers.base import LLMProvider, LLMResult
from src.schemas import EvaluationSchema, FeedbackSchema


class FakeProvider(LLMProvider):
    async def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        data = {
            EvaluationSchema: {
                "is_correct": False, "score": 30, "syntax_valid": True,
                "rubric": {"accuracy": 10, "reasoning": 10, "clarity": 10},
                "diagnostics": {"summary": "Falla con la lista vacia.", "failed_edge_cases": ["vacia"]},
                "detected_complexity": "O(n)", "error_category": "LOGIC_BOUNDARY",
            },
            FeedbackSchema: {
                "hint_level": 1, "socratic_question": "Que pasa si no hay elementos?",
                "pedagogical_tip": "Repasa que es un caso base.", "recommended_readings": ["Recursion"],
            },
        }[response_schema]
        return LLMResult(
            parsed=response_schema.model_validate(data), model_used="modelo-x",
            latency_ms=1200, tokens_in=300, tokens_out=80,
        )


def test_each_agent_call_is_traced_with_model_and_tokens() -> None:
    agents = build_graph_agents(FakeProvider())
    exercise_state = {
        "statement": "Suma una lista.", "constraints": ["n <= 10"], "critical_cases": ["vacia"],
        "model_solution": "def f(x): return sum(x)", "key_concepts": ["listas"],
    }
    state = {"exercise_internal": exercise_state, "student_code": "def f(x): return 0", "hints_given": 1}
    agents["verifier"](state)
    agents["tutor"](state)
    assert [agent for agent, _ in agents["calls"]] == ["verificador", "tutor"]

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        exercise = Ejercicio(
            id="EX-1", sesion_id=uuid.uuid4(), tema="Listas", dificultad="basico", enunciado="x",
            restricciones=[], sample_cases=[], key_concepts=[], critical_cases=[], solucion_modelo="x",
        )
        register_execution(db, exercise, "EVALUATE", 2500, agents["calls"])
        db.commit()
        rows = {t.agente: t for t in db.scalars(select(TrazaAuditoria))}

    assert set(rows) == {"verificador", "tutor", "orquestador"}
    assert rows["verificador"].modelo_usado == "modelo-x"
    assert (rows["tutor"].tokens_entrada, rows["tutor"].tokens_salida) == (300, 80)
    assert rows["orquestador"].latencia_ms == 2500
