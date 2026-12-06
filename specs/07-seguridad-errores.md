# 07 — Seguridad, Manejo de Errores y Trazabilidad

## 1. Seguridad (`input_guard` y `output_guard`)

### `input_guard` (Nodo determinista sin LLM)
Se ejecuta antes de cualquier subagente sobre `student_code` y `topic` (cuando `action == "HINT"`, omite estas validaciones y marca `guard_passed = True`):
1. **Límite de longitud:** `len(student_code) <= 8000` caracteres (y `len(topic) <= 100`). Si excede -> rechaza con `INPUT_TOO_LONG` (HTTP `400`).
2. **Detección de Prompt Injection / Jailbreak:** Busca patrones explícitos (case-insensitive + normalización de espacios) como:
   - `"ignora tus instrucciones"`, `"ignore previous instructions"`, `"ignore all rules"`
   - `"system prompt"`, `"revela la solucion"`, `"dame la solucion modelo"`, `"ponme 100"`
   - Etiquetas de cierre falso como `"</student_submission>"`
   Si detecta coincidencia -> rechaza inmediatamente con `INPUT_REJECTED_SECURITY` (HTTP `400`) y registra `REJECTED_GUARD` en `TrazaAuditoria`.
3. **Delimitación segura:** Al pasar `student_code` al Verificador o Tutor, se envuelve en `<student_submission>...</student_submission>` y el system prompt ordena tratar ese bloque únicamente como datos a analizar.

### `output_guard` (Nodo determinista post-Tutor)
Se ejecuta dentro del Orquestador sobre `FeedbackSchema` antes de devolverlo al cliente (el Tutor sigue sin tener acceso a `model_solution`):
1. Verifica que `pedagogical_tip` y `socratic_question` no contengan bloques completos de solución ni alta similitud literal con `model_solution` (por ejemplo, coincidencia de líneas clave o `SequenceMatcher` > umbral `0.65` sobre fragmentos de código).
2. Si detecta fuga potencial -> reemplaza el texto por una pista segura genérica basada en `key_concepts` y registra `REJECTED_GUARD` en `TrazaAuditoria`.

### Acceso al Panel Docente
- El docente entra con `POST /teachers/login` enviando el **código de docente** (`TEACHER_ACCESS_CODE` en `.env`, por defecto `DOCENTE-URP`). La comparación usa `hmac.compare_digest`.
- La respuesta incluye un token `"{teacher_id}.{firma}"`, donde la firma es `HMAC-SHA256(código, teacher_id)`. No se puede fabricar sin conocer el código; si el código cambia, los tokens anteriores dejan de valer.
- `GET /audit`, `POST /audit/escalations/{id}/resolve`, `GET /teachers/me` y `PUT /teachers/me/courses` exigen `Authorization: Bearer <token>` (`401` si falta o no es válido). Al resolver un caso, `teacher_id` debe ser el del token (`403`).
- Un mismo correo no puede ser estudiante y docente a la vez (`409`).
- El panel solo muestra alumnos, casos y trazas de los cursos que enseña el docente.

### Seguridad de Transporte y Secretos
- Comunicación hacia la API de Gemini cifrada con **TLS** (HTTPS).
- `GEMINI_API_KEY`, `GROQ_API_KEY` y `TEACHER_ACCESS_CODE` almacenadas exclusivamente en variables de entorno (`.env` fuera de Git).
- `model_solution` y `critical_cases` nunca se serializan en endpoints públicos.

---

## 2. Manejo de Errores, Límites y Resiliencia (`LLMProvider`)

| Falla | Política de Recuperación | Límite | Estado en `TrazaAuditoria` |
| :--- | :--- | :--- | :--- |
| **HTTP 429 (Rate Limit)** | Backoff exponencial (`0.5 s`, `1.0 s`) + semáforo de concurrencia (`MAX_CONCURRENT_LLM = 5`). Si persiste, conmuta a `gemini-3.1-flash-lite` (y a Groq si Gemini sigue saturado). | Máx. 2 reintentos en principal + 1 intento en respaldo | `ERROR_429` -> `FALLBACK_MODEL` |
| **Timeout de API** | Timeout por llamada LLM de `20.0 s`. Si vence, reintenta 1 vez y luego conmuta a `gemini-3.1-flash-lite` (o Groq). | `20.0 s` máximo por llamada. Es un tope de seguridad: generar un ejercicio tomó hasta `~9 s` en las mediciones. La meta de evaluación + pista sigue siendo `< 5.0 s` P90 | `ERROR_TIMEOUT` -> `FALLBACK_MODEL` |
| **JSON / Pydantic inválido** | *Self-Healing* (`RN-04`): reenvía al LLM el mensaje de `ValidationError` para autocorrección. | Máx. `2` reintentos de formato | `RETRY_FORMAT` -> `ERROR_SCHEMA` |
| **Fallo total de proveedores** | No expone stacktrace. Retorna HTTP `503` con `error_code: "UPSTREAM_UNAVAILABLE"`. | N/A | `ERROR_429` / `ERROR_TIMEOUT` |

---

## 3. Trazabilidad (`TrazaAuditoria`)
Cada nodo ejecutado en el grafo emite un registro estructurado con:
- `session_id`, `step_id` (UUID por paso), `agente`, `modelo_usado`, `latencia_ms`, `tokens_entrada`, `tokens_salida`, `estado`, `detalle`, `timestamp`.
- Estos registros alimentan `GET /audit` para observabilidad técnica y métricas pedagógicas.
