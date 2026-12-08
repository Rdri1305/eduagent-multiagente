# EduAgent — Entrega Integrante 2

**Responsabilidad:** Diagrama UML 1 (Contexto del Sistema) y evidencia del Subagente Generador
(`POST /sessions` y `POST /sessions/{id}/exercises` sin exponer `model_solution`).

---

## 1. Diagrama de Contexto del Sistema

![Diagrama de Contexto de EduAgent](../diagramas/01-contexto.png)

Fuente editable: [`docs/diagramas/01-contexto.svg`](../diagramas/01-contexto.svg).

El diagrama trata a EduAgent como una sola caja negra. Muestra quién lo usa, qué servicios externos
necesita y quién inicia cada comunicación.

### Actores

| Actor | Qué hace con el sistema | Historias de usuario |
| :--- | :--- | :--- |
| **Estudiante** | Elige su curso (cualquier materia), chatea con el tutor, pide ejercicios y pistas, y envía respuestas escritas o en foto. Ve su avance. | HU-01, HU-02, HU-03, HU-09, HU-10, HU-11, HU-13 |
| **Docente** | Entra con un código de docente, registra los cursos que enseña, ve solo a los alumnos de esos cursos, atiende los casos escalados y revisa qué hizo la IA. | HU-05, HU-06, HU-12 |

### Sistemas externos

| Sistema | Rol | Modelos usados (`src/config.py`) |
| :--- | :--- | :--- |
| **Google Gemini API** | Motor principal: genera y corrige ejercicios, da pistas, conversa con el alumno y lee fotos de la hoja. | `gemini-3.5-flash-lite` y respaldo `gemini-3.1-flash-lite` |
| **Groq API** | Respaldo automático si Gemini falla (HTTP 429 o tiempo agotado), lectura de fotos de respaldo y clasificador de ataques al prompt. | `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` (visión), `meta-llama/llama-prompt-guard-2-86m` |

**SQLite** se dibuja dentro de EduAgent porque no es un sistema externo: es un archivo local
(`eduagent.db` + `eduagent_checkpoints.db`) donde se guardan cuentas, cursos, ejercicios, intentos y trazas.
Se muestra para dejar claro dónde quedan los datos.

### Interacciones

| Desde → Hacia | Qué viaja | Protocolo |
| :--- | :--- | :--- |
| Estudiante → EduAgent | Mensajes de chat, pedidos de ejercicio y pista, respuestas (texto o foto) | HTTP / JSON |
| Docente → EduAgent | Login con código, cursos, consulta del panel, comentarios a casos escalados | HTTP / JSON + token firmado (HMAC) |
| EduAgent → Gemini | Pedidos de generación, corrección, pistas, chat e imágenes | HTTPS / JSON |
| EduAgent → Groq | Las mismas llamadas si Gemini falla, y la revisión de seguridad del texto del alumno | HTTPS / JSON |

### Decisiones de arquitectura que se ven en el diagrama

- **Dos proveedores de IA, no uno** (ADR-03). Si Gemini se satura, Groq responde. Favorece la
  **disponibilidad** y la **confiabilidad**.
- **El docente tiene un acceso distinto al del alumno** (ADR-07). El panel exige un token firmado que
  solo se obtiene con el código de docente. Favorece la **seguridad**.
- **Las fotos no se guardan** (ADR-06). Viajan a la IA y se descartan; en SQLite solo queda el texto.
  Favorece la **privacidad**.
- **El sistema es multimateria** (ADR-08). El curso lo definen los docentes, no está fijo en el código.

### Trazabilidad con la especificación

- [`specs/00-vision.md`](../../specs/00-vision.md): actores, alcance multimateria y sistemas externos.
- [`specs/01-historias-usuario.md`](../../specs/01-historias-usuario.md): qué pide y qué recibe cada actor.
- [`src/config.py`](../../src/config.py): dependencias externas reales (modelos de Gemini y Groq, SQLite).

---

## 2. Evidencia del Subagente Generador

### 2.1 Pruebas automatizadas

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_generador.py -v
```

**Resultado: 16 passed.**

![Salida de pytest del Generador](evidencias_integrante2/00-pytest-generador.png)

| Prueba | Qué comprueba |
| :--- | :--- |
| `test_generador_uses_contract_and_overrides_system_fields` | El Generador usa el contrato del ejercicio y el sistema fija los campos internos |
| `test_generador_prompt_includes_previous_topics` | No repite temas ya practicados |
| `test_generador_unifies_contradictory_ranges` (4 casos) | Corrige rangos contradictorios en el enunciado |
| `test_generador_rejects_statement_that_leaks_solution` | Rechaza un enunciado que filtra la solución |
| `test_log_trace_persists_row`, `test_trace_status_from_result` | Cada llamada deja una traza de auditoría |
| `test_create_session_reuses_student_by_email` | `POST /sessions` reutiliza al estudiante por su correo |
| `test_create_exercise_hides_internal_fields_and_persists` | **La API no expone `model_solution`, pero sí la guarda** |
| `test_create_exercise_explicit_difficulty_and_fallback_trace` | Respeta la dificultad pedida y registra el respaldo |
| `test_create_exercise_rejects_attack_in_topic` | Un ataque en el tema se bloquea con HTTP 400 |
| `test_create_exercise_unknown_session_returns_404` | Sesión inexistente → HTTP 404 |
| `test_missing_api_key_returns_controlled_503` | Sin clave de IA → HTTP 503 controlado |
| `test_create_exercise_upstream_failure_returns_503_and_traces` | Si la IA cae → HTTP 503 y queda la traza |

### 2.2 Evidencia en vivo (Swagger, IA real)

Servidor corriendo con IA real (Gemini) y una base de datos limpia, probado desde
`http://127.0.0.1:8000/docs`.

**Paso 1 — `POST /api/v1/sessions`:** crea la sesión de la alumna en *Matemática Discreta*. Responde `201`.

![POST /sessions en Swagger](evidencias_integrante2/01-post-sessions.png)

**Paso 2 — `POST /api/v1/sessions/{session_id}/exercises`** con el tema *Tablas de verdad*. Responde `201`
con el ejercicio. La respuesta trae `statement`, `constraints`, `status`, etc., **pero no `model_solution`**.

![POST /exercises en Swagger](evidencias_integrante2/02-post-exercises.png)

**Paso 3 — La solución existe, pero queda oculta.** Comparando la base de datos con la respuesta de la API:
el ejercicio guardó una solución modelo de 362 caracteres, sus conceptos clave y sus casos críticos.
Ninguno de esos campos sale en la API. El Verificador y el Tutor los usan internamente para corregir y dar pistas.

![Solución guardada vs. respuesta de la API](evidencias_integrante2/03-solucion-oculta.png)

La traza de auditoría confirma que el ejercicio lo generó el agente `generador` con `gemini-3.5-flash-lite`
en 2538 ms (557 tokens de entrada, 413 de salida), estado `SUCCESS`.

### Cómo se garantiza en el código

- `ExercisePublicSchema` (`src/schemas/exercise.py`) es el único modelo de respuesta del endpoint y **no tiene**
  los campos `model_solution`, `key_concepts` ni `critical_cases`. FastAPI filtra todo lo que no esté en ese esquema.
- `ExerciseInternalSchema` sí los tiene, pero solo se usa dentro del servidor y para guardar en SQLite.
- Si el texto del enunciado contuviera la solución, el Generador lo rechaza antes de responder (`test_generador_rejects_statement_that_leaks_solution`).

---

## 3. Cómo reproducirlo

1. Arrancar el servidor (ver [README](../../README.md)):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.main:app --port 8000
   ```
2. Abrir `http://127.0.0.1:8000/docs`.
3. En **POST /api/v1/sessions** → *Try it out* → cuerpo:
   ```json
   { "student_name": "Ana Prueba", "student_email": "ana.prueba@urp.edu.pe", "course": "Matemática Discreta", "initial_difficulty": "basico" }
   ```
4. Copiar el `session_id` de la respuesta.
5. En **POST /api/v1/sessions/{session_id}/exercises** → pegar el `session_id` → cuerpo `{ "topic": "Tablas de verdad" }`.
6. Verificar que la respuesta no contiene `model_solution`.
