# 06 — Grafo de Estados en LangGraph (`StateGraph`)

## 1. Estado Compartido (`EduAgentState`)

```python
from typing import Literal, Optional, TypedDict

class EduAgentState(TypedDict):
    # Identificadores y control de flujo
    session_id: str
    exercise_id: Optional[str]
    action: Literal["GENERATE", "EVALUATE", "HINT"]

    # Parámetros de generación
    topic: Optional[str]
    difficulty: Literal["basico", "intermedio", "avanzado"]

    # Datos del ejercicio (internos en estado, filtrados al responder al cliente)
    exercise_internal: Optional[dict]   # ExerciseInternalSchema serializado
    hints_given: int                    # 0..3
    attempts_count: int                 # 0..3
    exercise_status: Literal["ACTIVE", "SOLVED", "ESCALATED", "REVIEWED_BY_TEACHER"]

    # Entrada del estudiante
    student_code: Optional[str]
    guard_passed: bool
    guard_reason: Optional[str]

    # Salidas de subagentes
    evaluation: Optional[dict]          # EvaluationSchema serializado
    feedback: Optional[dict]            # FeedbackSchema serializado

    # Control de errores y trazabilidad
    escalated_to_teacher: bool
    error_code: Optional[str]
    error_message: Optional[str]
```

> **Checkpointing:** El grafo se compila con un checkpointer de LangGraph (`SqliteSaver` en MVP) usando `thread_id = session_id` para persistir y reanudar el estado de la sesión.

---

## 2. Diagrama del Grafo

```mermaid
flowchart TD
    START([START]) --> input_guard["input_guard"]
    input_guard -->|"guard_passed == False"| abort_security["abort_security (HTTP 400)"]
    input_guard -->|"action == GENERATE"| generador["Subagente Generador"]
    input_guard -->|"action == EVALUATE"| verificador["Subagente Verificador"]
    input_guard -->|"action == HINT"| check_hint{"hints_given < 3?"}

    generador --> END_NODE([END])

    verificador -->|"is_correct == True"| mark_solved["mark_solved + adaptatividad (RN-05)"]
    mark_solved --> END_NODE

    verificador -->|"is_correct == False y attempts >= 3"| escalate["escalate_to_teacher (RN-01)"]
    escalate --> END_NODE

    verificador -->|"is_correct == False y attempts < 3 y hints_given < 3"| tutor["Subagente Tutor Guia"]
    verificador -->|"is_correct == False y attempts < 3 y hints_given == 3"| END_NODE

    check_hint -->|"Si"| tutor
    check_hint -->|"No"| escalate_or_reject["hint_limit_reached (HTTP 409)"]
    escalate_or_reject --> END_NODE

    tutor --> output_guard["output_guard"]
    output_guard --> END_NODE
    abort_security --> END_NODE
```

---

## 3. Reglas de Transición Condicional (Deterministas)

1. **Después de `input_guard` (`route_after_input_guard`):**
   - Si `action == "HINT"`, `input_guard` omite la validación de `student_code`/`topic` y marca `guard_passed = True`.
   - Si `not state["guard_passed"]` -> `abort_security`.
   - Si `action == "GENERATE"` -> `generador`.
   - Si `action == "EVALUATE"` -> `verificador`.
   - Si `action == "HINT"` -> verificar `hints_given < 3`; si es verdadero -> `tutor`, si no -> `hint_limit_reached`.

2. **Después de `verificador` (`route_after_verifier`):**
   - Si `evaluation["is_correct"] == True`:
     - Actualiza `exercise_status = "SOLVED"`.
     - Aplica `RN-05` (sube `difficulty` si `score >= 80.0` y `attempts_count <= 2`).
     - Termina sin invocar al Tutor.
   - Si `evaluation["is_correct"] == False`:
     - Si `attempts_count >= 3`:
       - Cambia `exercise_status = "ESCALATED"`, `escalated_to_teacher = True` (`RN-01`), aplica `RN-05` (baja `difficulty`), termina.
     - Si `attempts_count < 3` y `hints_given < 3`:
       - Incrementa `hints_given += 1` y transiciona a `tutor`.
     - Si `attempts_count < 3` y `hints_given == 3`:
       - Termina devolviendo la evaluación sin generar nueva pista.

3. **Después de `tutor` (`output_guard`):**
   - Siempre pasa por `output_guard` antes de llegar a `END`.
