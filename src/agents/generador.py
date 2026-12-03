"""Subagente 1: Generador de Retos (specs/05-agentes/generador.md).

Recibe un `GeneratorInput` y devuelve un `ExerciseInternalSchema` completo
(incluye `model_solution` y `critical_cases`, que son INTERNOS). La proyección
pública sin esos campos se hace con `to_public_schema`.
"""

import re
import uuid

from src.providers.base import LLMProvider, LLMResult, LLMUpstreamError
from src.schemas.exercise import ExerciseInternalSchema, GeneratorInput

AGENT_NAME = "generador"
GENERATOR_TEMPERATURE = 0.4

DIFFICULTY_GUIDE = {
    "basico": (
        "Un solo concepto, operaciones directas sobre la estructura "
        "(insertar, recorrer, buscar). Entradas pequeñas. Solución de 10-25 líneas."
    ),
    "intermedio": (
        "Combina dos operaciones o requiere manejar casos borde (vacío, un elemento, "
        "duplicados). Se espera complejidad razonable, por ejemplo O(n) u O(n log n)."
    ),
    "avanzado": (
        "Requiere diseñar el algoritmo, justificar la complejidad y manejar varios casos "
        "límite. Puede combinar estructuras (p. ej. pila + cola, árbol + recursión)."
    ),
}

SYSTEM_PROMPT = """Eres el Subagente Generador de Retos de EduAgent, especialista en diseño \
educativo para el curso universitario "Estructuras de Datos".

Tu única tarea es crear UN ejercicio de programación sobre el tema y la dificultad pedidos, \
y devolverlo en el JSON del esquema indicado.

Campos que debes generar:
- statement: enunciado autocontenido en Markdown, resoluble en Python o pseudocódigo \
estructurado. Describe el problema, el formato de entrada y el de salida.
- constraints: restricciones técnicas (tamaños, rangos, complejidad esperada).
- sample_cases: 1 a 3 casos de ejemplo visibles, con "in" (entrada) y "out" (salida esperada).
- key_concepts: conceptos teóricos clave que el estudiante debe aplicar (los usará el Tutor).
- critical_cases: casos borde o críticos para evaluar la solución (lista vacía, un nodo, \
duplicados, desbordes, etc.). Son INTERNOS y no se mostrarán al estudiante.
- model_solution: solución modelo correcta y completa en Python. Es INTERNA.

Reglas obligatorias:
1. NUNCA incluyas la solución, fragmentos de código de la solución ni pistas explícitas \
dentro de statement.
2. NUNCA menciones los critical_cases dentro de statement.
3. No generes ejercicios fuera del tema solicitado ni fuera del curso Estructuras de Datos.
4. Ajusta la complejidad del reto al nivel de dificultad indicado.
5. Escribe todo en español.
6. Coherencia: los rangos de entrada deben ser idénticos en statement y en constraints, y \
todos los casos de sample_cases y critical_cases deben cumplirlos.
"""


def build_user_prompt(data: GeneratorInput) -> str:
    """Construye el prompt de usuario con los parámetros del ejercicio."""
    lines = [
        f"Curso: {data.course}",
        f"Tema: {data.topic}",
        f"Dificultad: {data.difficulty} — {DIFFICULTY_GUIDE[data.difficulty]}",
    ]
    if data.previous_topics:
        lines.append(
            "Temas ya practicados en esta sesión (evita repetir el mismo ejercicio): "
            + ", ".join(data.previous_topics)
        )
    lines.append("Genera el ejercicio ahora.")
    return "\n".join(lines)


def new_exercise_id() -> str:
    """Genera un identificador único y legible para el ejercicio."""
    return f"EX-{uuid.uuid4().hex[:12].upper()}"


def statement_leaks_solution(exercise: ExerciseInternalSchema) -> bool:
    """Detecta si el enunciado contiene la solución modelo (o una parte sustancial)."""
    statement = exercise.statement.lower()
    solution_lines = [
        line.strip().lower()
        for line in exercise.model_solution.splitlines()
        if len(line.strip()) >= 25
    ]
    if exercise.model_solution.strip().lower() in statement:
        return True
    leaked = [line for line in solution_lines if line in statement]
    return len(leaked) >= 2


def unify_ranges(exercise: ExerciseInternalSchema) -> ExerciseInternalSchema:
    """Si un texto dice "0 ≤ N" y el otro "1 ≤ N", deja ambos en "0 ≤ N".

    El LLM a veces se contradice entre el enunciado y las restricciones.
    """
    statement, constraints = exercise.statement, list(exercise.constraints)
    for var in re.findall(r"\b0 ≤ (\w+)", " ".join([statement, *constraints])):
        one = rf"\b1 ≤ {var}\b"
        zero = f"0 ≤ {var}"
        statement = re.sub(one, zero, statement)
        constraints = [re.sub(one, zero, c) for c in constraints]
    return exercise.model_copy(update={"statement": statement, "constraints": constraints})


async def generate_exercise(
    provider: LLMProvider, data: GeneratorInput
) -> LLMResult[ExerciseInternalSchema]:
    """Genera un ejercicio completo (uso interno) mediante el LLMProvider.

    El `exercise_id`, `topic` y `difficulty` se fijan desde el sistema y no se
    confía en lo que devuelva el modelo para esos campos.
    """
    result = await provider.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=build_user_prompt(data),
        response_schema=ExerciseInternalSchema,
        temperature=GENERATOR_TEMPERATURE,
    )

    exercise = result.parsed.model_copy(
        update={
            "exercise_id": new_exercise_id(),
            "topic": data.topic,
            "difficulty": data.difficulty,
        }
    )
    exercise = unify_ranges(exercise)
    if statement_leaks_solution(exercise):
        raise LLMUpstreamError(
            "El Generador incluyó la solución modelo dentro del enunciado.",
            error_code="ERROR_SCHEMA",
        )

    result.parsed = exercise
    return result
