import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import ValidationError
from src.providers.base import LLMResult
from src.agents.verificador import verify_submission, SYSTEM_PROMPT
from src.schemas.evaluation import EvaluationSchema, VerifierInput


def _eval(score, ok, cat="NONE"):
    a, r, c = {85: (45, 25, 15), 60: (30, 20, 10)}[score]
    return EvaluationSchema(
        score=float(score), is_correct=ok, error_category=cat,
        rubric={"accuracy": a, "reasoning": r, "clarity": c},
        syntax_valid=True,
        detected_complexity="O(n)",
        diagnostics={"summary": "Diagnostico de prueba"},
    )


def _result(parsed):
    return LLMResult(parsed=parsed, model_used="gemini-2.5-flash", latency_ms=10)


def _provider(result):
    p = MagicMock()
    p.generate_structured = AsyncMock(return_value=result)
    return p


def _input():
    return VerifierInput(
        statement="Calcular la altura de un arbol binario",
        student_code="def h(): pass",
        model_solution="x",
        key_concepts=["recursion"],
        constraints=["n <= 1000"],
        critical_cases=["arbol vacio"],
    )


@pytest.mark.asyncio
async def test_aprobado():
    p = _provider(_result(_eval(85, True)))
    res = await verify_submission(p, _input())
    assert res.parsed.is_correct and res.parsed.score >= 70


@pytest.mark.asyncio
async def test_desaprobado():
    p = _provider(_result(_eval(60, False, "LOGIC_BOUNDARY")))
    res = await verify_submission(p, _input())
    assert not res.parsed.is_correct and res.parsed.error_category != "NONE"


@pytest.mark.asyncio
async def test_temperatura_y_envoltorio():
    p = _provider(MagicMock())
    await verify_submission(p, _input())
    kw = p.generate_structured.call_args.kwargs
    assert kw["temperature"] == 0.1
    assert "<student_submission>" in kw["user_prompt"]
    assert "</student_submission>" in kw["user_prompt"]
    assert "Nunca" in SYSTEM_PROMPT


def test_error_de_rubrica_rn03():
    with pytest.raises(ValidationError):  # score != suma de rubrica
        EvaluationSchema(
            score=90.0, is_correct=True, error_category="NONE",
            rubric={"accuracy": 10, "reasoning": 10, "clarity": 10},
            syntax_valid=True, detected_complexity="O(n)",
            diagnostics={"summary": "Diagnostico de prueba"},
        )



@pytest.mark.asyncio
async def test_verifier_sends_the_photo_to_the_model():
    p = _provider(_result(_eval(85, True)))
    await verify_submission(p, _input(), image="data:image/jpeg;base64,/9j/")
    assert p.generate_structured.call_args.kwargs["image"] == "data:image/jpeg;base64,/9j/"
    assert "FOTO" in SYSTEM_PROMPT


@pytest.mark.asyncio
async def test_verifier_without_photo_sends_no_image():
    p = _provider(_result(_eval(85, True)))
    await verify_submission(p, _input())
    assert "image" not in p.generate_structured.call_args.kwargs
