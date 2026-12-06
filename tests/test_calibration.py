"""Calibracion con API REAL (opcional). Gasta cuota de Gemini o Groq.

  pytest -m real_api -v -s

Variables opcionales (para planes gratuitos con limites por minuto/dia):
  CALIBRATION_N      repeticiones por solucion (default 5)
  CALIBRATION_SLEEP  segundos de pausa entre llamadas (default 0; usa 5 para 15 req/min)
"""
import asyncio
import json
import os
import pathlib

import pytest

from src.agents.verificador import verify_submission
from src.api.deps import get_llm_provider
from src.schemas.evaluation import VerifierInput

DATA = json.loads(
    (pathlib.Path(__file__).parent / "fixtures/calibration_dataset.json").read_text("utf-8")
)
N = int(os.getenv("CALIBRATION_N", "5"))
SLEEP = float(os.getenv("CALIBRATION_SLEEP", "0"))


@pytest.mark.real_api
@pytest.mark.asyncio
async def test_acuerdo_90_por_ciento():
    provider = get_llm_provider()
    agree = total = correct_vs_expected = 0
    for item in DATA:
        inp = VerifierInput(
            statement="Implementa la funcion pedida sobre un arbol binario",
            student_code=item["student_code"],
            model_solution="(referencia)",
            key_concepts=["arboles", "recursion"],
            constraints=["n <= 1000"],
            critical_cases=["arbol vacio", "un solo nodo"],
        )
        verdicts = []
        for _ in range(N):
            verdicts.append((await verify_submission(provider, inp)).parsed.is_correct)
            if SLEEP:
                await asyncio.sleep(SLEEP)
        majority = max(set(verdicts), key=verdicts.count)
        agree += verdicts.count(majority)
        total += N
        correct_vs_expected += int(majority == item["expected_is_correct"])
        print(f"{item['id']:5} esperado={item['expected_is_correct']!s:5} veredictos={verdicts}")

    print(f"\nAcuerdo entre repeticiones: {agree}/{total} = {agree/total:.0%}")
    print(f"Veredicto mayoritario correcto: {correct_vs_expected}/{len(DATA)}")
    assert agree / total >= 0.90