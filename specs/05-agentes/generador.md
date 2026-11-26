# 05.2 — Subagente 1: Generador de Retos

## 1. Rol
Especialista en diseño educativo para el curso piloto **Estructuras de Datos**. Genera enunciados claros en Markdown, restricciones técnicas, casos de ejemplo visibles, conceptos clave para el Tutor y una solución modelo oculta con casos críticos.

## 2. Contrato de Entrada (`GeneratorInput`)
```python
class GeneratorInput(BaseModel):
    topic: str = Field(min_length=2, max_length=100)
    difficulty: Literal["basico", "intermedio", "avanzado"]
    course: str = "Estructuras de Datos"
    previous_topics: list[str] = Field(default_factory=list)
```

## 3. Contrato de Salida Interna (`ExerciseInternalSchema`)
```python
class SampleCase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    in_: str = Field(alias="in")
    out: str

class ExerciseInternalSchema(BaseModel):
    exercise_id: str
    topic: str
    difficulty: Literal["basico", "intermedio", "avanzado"]
    statement: str = Field(min_length=20)
    constraints: list[str] = Field(min_length=1)
    sample_cases: list[SampleCase] = Field(min_length=1)
    key_concepts: list[str] = Field(min_length=1)
    critical_cases: list[str] = Field(min_length=1)
    model_solution: str = Field(min_length=10)
```
> **Proyección pública (`ExercisePublicSchema`):** El Orquestador omite `key_concepts`, `critical_cases` y `model_solution` antes de responder al cliente.

## 4. Reglas del Subagente
- Usar salida estructurada nativa de Gemini (`response_mime_type="application/json"`, `response_schema=ExerciseInternalSchema`).
- Temperatura sugerida: `0.4` (suficiente variedad sin perder coherencia).
- El enunciado debe ser autocontenido y resoluble en código Python o pseudocódigo estructurado.

## 5. Qué NO debe hacer
- **No** incluir la solución ni pistas explícitas dentro de `statement`.
- **No** generar ejercicios fuera de la temática solicitada.

## 6. Fallos
- Si falta `model_solution`, `sample_cases` o algún campo obligatorio, Pydantic rechaza la salida y el Orquestador dispara `RETRY_FORMAT` (`RN-04`).
