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
    "basico": "Un solo concepto, aplicado de forma directa. Se resuelve en pocos minutos.",
    "intermedio": "Combina dos conceptos o exige manejar algún caso especial.",
    "avanzado": "Exige analizar, justificar el procedimiento y relacionar varios conceptos.",
}

SYSTEM_PROMPT = """Eres el Subagente Generador de Retos de EduAgent, especialista en diseño \
educativo para cualquier materia.

Tu única tarea es crear UN ejercicio sobre la materia, el tema y la dificultad pedidos, y \
devolverlo en el JSON del esquema indicado.

Campos que debes generar:
- statement: enunciado autocontenido en Markdown. Se responde por escrito, sin dibujos. En \
programación, indica también el formato de entrada y de salida.
- constraints: condiciones que debe cumplir la respuesta (datos, límites, extensión, unidades).
- sample_cases: SOLO en ejercicios de programación, 1 a 3 casos con "in" (entrada) y "out" \
(salida esperada). En las demás materias devuelve una lista vacía.
- key_concepts: conceptos clave que el estudiante debe aplicar (los usará el Tutor).
- critical_cases: puntos o errores frecuentes para evaluar la respuesta. Son INTERNOS.
- model_solution: respuesta correcta y completa, con su procedimiento o justificación. En \
programación, código en Python. Es INTERNA.

Reglas obligatorias:
1. NUNCA incluyas la solución ni pistas explícitas dentro de statement ni de constraints.
2. NUNCA menciones los critical_cases dentro de statement.
3. No te salgas de la materia ni del tema solicitados. Usa solo datos y hechos correctos.
4. Ajusta la complejidad del reto al nivel de dificultad indicado.
5. Escribe todo en español con buena ortografía y tildes (salvo ejercicios de idiomas). Escribe las \
fórmulas y expresiones matemáticas en LaTeX: $...$ dentro del texto (por ejemplo $x^2 + 3x = 0$) y \
$$...$$ en una línea aparte para las ecuaciones importantes. Usa LaTeX solo para matemática, no para \
texto normal, y no uses tablas.
6. Coherencia: los rangos de entrada deben ser idénticos en statement y en constraints, y \
todos los casos de sample_cases y critical_cases deben cumplirlos.
"""


def build_user_prompt(data: GeneratorInput) -> str:
    """Construye el prompt de usuario con los parámetros del ejercicio."""
    lines = [
        f"Materia: {data.course}",
        f"Tema: {data.topic}",
        f"Dificultad: {data.difficulty} — {DIFFICULTY_GUIDE[data.difficulty]}",
    ]
    if data.previous_topics:
        lines.append(
            "Temas ya practicados en esta sesión (evita repetir el mismo ejercicio): "
            + ", ".join(data.previous_topics)
        )
    lines.append(
        "Si la materia o el tema trata de programación, algoritmos o estructuras de datos, el ejercicio "
        "DEBE pedir escribir una función en Python y traer sample_cases. Si es de otra materia, "
        "debe responderse en 10 líneas como máximo y sin consultar libros: no pidas citas "
        "textuales. Usa solo hechos, fechas y nombres de los que estés seguro. Esta indicación es "
        "para ti: no la copies en constraints."
    )
    lines.append(
        "Escribe con ortografía correcta y todas las tildes (por ejemplo: relación, monarquía, "
        "máximo, ecuación, oxígeno)."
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
