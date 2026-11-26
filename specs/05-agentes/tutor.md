# 05.4 — Subagente 3: Tutor Guía (Socrático)

## 1. Rol
Guía pedagógico interactivo. Formula preguntas reflexivas y pistas graduales (`hint_level` 1, 2 o 3) para ayudar al estudiante a descubrir el error por sí mismo.

## 2. Contrato de Entrada (`TutorInput`)
```python
class TutorInput(BaseModel):
    statement: str
    key_concepts: list[str]
    hint_level: Literal[1, 2, 3]
    diagnostics_summary: str | None = None
    failed_edge_cases: list[str] = Field(default_factory=list)
    error_category: str | None = None
    student_code: str | None = None
```
> **Regla crítica de aislamiento (`RN-01`):** `TutorInput` **JAMÁS** incluye `model_solution` ni `critical_cases` ocultos.

## 3. Contrato de Salida (`FeedbackSchema`)
```python
class FeedbackSchema(BaseModel):
    hint_level: Literal[1, 2, 3]
    socratic_question: str = Field(min_length=10)
    pedagogical_tip: str = Field(min_length=10)
    recommended_readings: list[str] = Field(min_length=1)
```

## 4. Comportamiento por Nivel (`RN-02`)
- **Nivel 1:** Recordatorio teórico del concepto clave (`key_concepts`) y pregunta abierta.
- **Nivel 2:** Señala el punto crítico o categoría de error (`diagnostics_summary` / `failed_edge_cases`) sin dar el código corregido.
- **Nivel 3:** Esquema general paso a paso de la estrategia de solución en lenguaje natural, sin escribir la implementación final.

## 5. Qué NO debe hacer
- **No** escribir código completo ni bloques de código que resuelvan el ejercicio.
- **No** revelar la solución ni reescribir el algoritmo completo del estudiante.
- Toda salida pasa por `output_guard` antes de llegar al cliente.
