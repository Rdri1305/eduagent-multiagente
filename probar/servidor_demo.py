"""Servidor de EduAgent en MODO SIMULADO (sin API key ni internet).

Usa la app real (endpoints, grafo LangGraph, guards, base de datos e interfaz) y
solo reemplaza el modelo de IA por respuestas fijas. Sirve para comprobar el flujo;
NO es evidencia de que Gemini o Groq respondan bien.

Uso, desde la raiz del repo:  python probar/servidor_demo.py
"""

import ast
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Base de datos aparte, y sin claves: nada de esta demo sale a internet.
os.environ["DATABASE_URL"] = "sqlite:///./eduagent_demo.db"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.chdir(ROOT)

import uvicorn  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

import src.api.routes_exercises as routes_exercises  # noqa: E402
import src.graph.service as graph_service  # noqa: E402
from src.api.deps import get_llm_provider  # noqa: E402
from src.main import app  # noqa: E402
from src.providers.base import LLMProvider, LLMResult  # noqa: E402
from src.schemas import EvaluationSchema, ExerciseInternalSchema, FeedbackSchema  # noqa: E402
from src.schemas.chat import AssistantReply  # noqa: E402
from src.schemas.interpretacion import Interpretacion  # noqa: E402

PORT = 8001

EXERCISE = {
    "exercise_id": "demo",
    "topic": "demo",
    "difficulty": "basico",
    "statement": (
        "**[EJERCICIO SIMULADO]** Escribe la función `balanceado(texto)` que reciba una "
        "cadena con los caracteres `(`, `)`, `[` y `]` y devuelva `True` si todos los "
        "símbolos abren y cierran en el orden correcto, o `False` si no."
    ),
    "constraints": ["0 <= longitud <= 10^4", "Complejidad esperada O(n)"],
    "sample_cases": [{"in": "([])", "out": "True"}, {"in": "([)]", "out": "False"}],
    "key_concepts": ["pila (LIFO)", "apilar y desapilar"],
    "critical_cases": ["cadena vacía", "quedan símbolos abiertos al final"],
    "model_solution": (
        "def balanceado(texto):\n"
        "    pares = {')': '(', ']': '['}\n"
        "    pila = []\n"
        "    for c in texto:\n"
        "        if c in pares:\n"
        "            if not pila or pila.pop() != pares[c]:\n"
        "                return False\n"
        "        else:\n"
        "            pila.append(c)\n"
        "    return not pila\n"
    ),
}

HINTS = {
    1: (
        "¿Qué símbolo abierto debería cerrarse primero: el más antiguo o el más reciente?",
        "Recuerda que en una pila el último elemento en entrar es el primero en salir.",
    ),
    2: (
        "¿Qué contiene tu estructura cuando ya recorriste toda la cadena?",
        "Revisa el caso en que quedan símbolos abiertos sin cerrar al terminar.",
    ),
    3: (
        "¿Puedes describir qué haces al ver un símbolo que abre y qué haces al ver uno que cierra?",
        "Recorre la cadena; guarda lo que abre, compara lo que cierra con lo último guardado "
        "y al final comprueba que no sobre nada.",
    ),
}


def _evaluate(prompt: str) -> dict:
    """Evaluacion por reglas simples: no ejecuta el codigo del estudiante."""
    code = prompt.rsplit("<student_submission>", 1)[1].split("</student_submission>")[0]
    try:
        ast.parse(code.strip())
        syntax = True
    except SyntaxError:
        syntax = False
    uses_stack = ".append(" in code and ".pop(" in code
    checks_end = "return not " in code or "len(" in code or "== []" in code

    if syntax and uses_stack and checks_end:
        rubric, failed, category = (48, 27, 18), [], "NONE"
        summary = "[SIMULADO] Usa una pila y comprueba que quede vacía."
    elif not syntax:
        rubric, failed, category = (5, 5, 5), ["no se puede interpretar"], "SYNTAX_ERROR"
        summary = "[SIMULADO] El código tiene un error de sintaxis."
    else:
        rubric, failed, category = (20, 12, 12), ["quedan símbolos abiertos"], "LOGIC_BOUNDARY"
        summary = "[SIMULADO] Falla cuando quedan símbolos abiertos al final."
    return {
        "is_correct": category == "NONE",
        "score": sum(rubric),
        "rubric": dict(zip(("accuracy", "reasoning", "clarity"), rubric)),
        "syntax_valid": syntax,
        "diagnostics": {"summary": summary, "failed_edge_cases": failed},
        "detected_complexity": "O(N)",
        "error_category": category,
    }


class SimulatedProvider(LLMProvider):
    async def generate_structured(
        self, system_prompt, user_prompt, response_schema, temperature=0.2, image=None
    ):
        if response_schema is ExerciseInternalSchema:
            data = EXERCISE
        elif response_schema is EvaluationSchema:
            data = _evaluate(user_prompt)
        elif response_schema is FeedbackSchema:
            level = next(n for n in (1, 2, 3) if f"(hint_level): {n}" in user_prompt)
            question, tip = HINTS[level]
            data = {
                "hint_level": level,
                "socratic_question": question,
                "pedagogical_tip": f"[SIMULADO] {tip}",
                "recommended_readings": ["Pilas (LIFO)"],
            }
        elif response_schema is AssistantReply:
            message = user_prompt.split("<mensaje>")[1].split("</mensaje>")[0].lower()
            wants_practice = "ejercicio" in message or "practicar" in message
            data = {
                "reply": "[SIMULADO] ¿Qué parte del tema te cuesta más?",
                "practice_topic": "Pilas" if wants_practice else None,
            }
        elif response_schema is Interpretacion:
            # Sin IA no se corrigen errores de tipeo: se usa el texto tal cual
            text = user_prompt.split("<texto>")[1].split("</texto>")[0].strip()
            data = {"corrected": text, "confident": True, "suggestions": []}
        else:
            raise TypeError(f"Esquema no simulado: {response_schema}")
        return LLMResult(
            parsed=response_schema.model_validate(data),
            model_used="SIMULADO",
            latency_ms=1,
            tokens_in=0,
            tokens_out=0,
        )


BANNER = (
    '<div style="background:#b45309;color:#fff;text-align:center;padding:8px;'
    'font-weight:600">MODO SIMULADO: las respuestas son fijas, no vienen de una IA real</div>'
)


async def index(_request):
    html = (ROOT / "src" / "static" / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("<body>", "<body>" + BANNER, 1))


provider = SimulatedProvider()
app.dependency_overrides[get_llm_provider] = lambda: provider
routes_exercises.get_llm_provider = lambda: provider  # ahi se llama directo, sin Depends
graph_service.CHECKPOINT_PATH = Path("eduagent_demo_checkpoints.db")
app.router.routes.insert(0, Route("/", index))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
