# 02 — Reglas de Negocio (RN)

## RN-01: Política Anti-Solución Directa y Escalamiento Humano
- El sistema **nunca** revela `model_solution` ni una implementación completa equivalente al estudiante.
- El Subagente Tutor Guía **no recibe** `model_solution` en su entrada ni en el estado que consume.
- **Condición de escalamiento:** Un ejercicio tiene un máximo de **`MAX_ATTEMPTS = 3`** intentos de evaluación y **`MAX_HINTS = 3`** niveles de pista.
- Si el estudiante alcanza `attempts_count == 3` con `is_correct == false` (haya o no agotado las `3` pistas), el estado del ejercicio cambia a `ESCALATED` y se deriva al Panel Docente (`CU-05`) para aprobación/intervención humana, evitando que el ejercicio quede bloqueado en `ACTIVE` sin intentos disponibles.

## RN-02: Escalamiento Estricto de Pistas
- Existe un contador único por ejercicio: `hints_given` (rango entero `0..3`, inicializado en `0`).
- Cada intento fallido (`is_correct == false`) o solicitud explícita de pista (`POST /exercises/{id}/hints`) incrementa `hints_given` en `1` (hasta un máximo de `3`), entregando siempre el siguiente nivel sin saltar pasos:
  - **Nivel 1:** Recordatorio teórico del concepto clave (sin señalar la línea exacta del error).
  - **Nivel 2:** Señalamiento del punto crítico, caso borde o error lógico específico detectado.
  - **Nivel 3:** Esquema general o pseudocódigo conceptual de alto nivel de los pasos a seguir (sin código ejecutable completo).
- Si el estudiante ya está en `hints_given == 3` y envía un intento fallido (si aún le quedan intentos de los 3 permitidos), recibe la evaluación del Verificador y un recordatorio de la pista Nivel 3 sin subir de nivel.

## RN-03: Ponderación de Rúbrica Analítica y Umbral de Aprobación
Toda evaluación del Subagente Verificador Lógico debe desglosar el puntaje total (`0.0` a `100.0`) en tres criterios obligatorios:
1. **Exactitud (`accuracy`):** `0` a `50` puntos (cumplimiento funcional y manejo de casos críticos).
2. **Razonamiento y Eficiencia (`reasoning`):** `0` a `30` puntos (complejidad temporal/espacial adecuada y lógica sólida).
3. **Claridad (`clarity`):** `0` a `20` puntos (estructura legible, nombres claros y orden).

- **Invariante:** `score == round(accuracy + reasoning + clarity, 2)`.
- **Umbral de aprobación:** `is_correct = true` si y solo si `score >= 70.0` **y** `syntax_valid == true` **y** `len(failed_edge_cases) == 0`. En cualquier otro caso, `is_correct = false`.

## RN-04: Contrato Estructurado Obligatorio (Self-Healing)
- Ninguna respuesta de un subagente se acepta ni se entrega al estudiante sin pasar por validación estricta de **Pydantic V2**.
- Si el LLM devuelve JSON inválido o que viola restricciones del esquema (por ejemplo, `score` fuera de rango o suma inconsistente con la rúbrica), el Orquestador ejecuta un reintento automático de corrección de formato (`MAX_FORMAT_RETRIES = 2`), adjuntando el error de validación de Pydantic en el prompt de recuperación.
- Si tras 2 reintentos el formato sigue siendo inválido, se registra `STATUS_SCHEMA_ERROR` en `TrazaAuditoria` y se responde HTTP `503` con mensaje amigable.

## RN-05: Regla de Adaptatividad de Dificultad
Cada sesión mantiene `current_difficulty` (`basico` | `intermedio` | `avanzado`) y contadores de desempeño reciente:
- **Subir dificultad:** Si el estudiante resuelve un ejercicio (`is_correct == true`) con `score >= 80.0` en `attempts_count <= 2`, la dificultad sugerida para el siguiente ejercicio sube un nivel (hasta `avanzado`).
- **Bajar dificultad:** Si el estudiante agota los 3 intentos sin aprobar o el ejercicio pasa a `ESCALATED`, la dificultad sugerida para el siguiente ejercicio baja un nivel (hasta `basico`).
- **Mantener dificultad:** En cualquier otro caso (por ejemplo, aprueba con `70–79` o en el 3.er intento), se mantiene el nivel actual.
