# 05.1 — Agente Principal: Orquestador Central

## 1. Rol y Naturaleza
- **Tipo:** Grafo de estados determinista en **LangGraph** (`StateGraph`).
- **Regla fundamental:** El Orquestador **NO utiliza un LLM** para decidir rutas. Toda transición entre nodos se resuelve mediante funciones de enrutamiento deterministas sobre el estado compartido (`EduAgentState`).
- **Patrón:** *Mediator* + *State Machine*. Ningún subagente se comunica directamente con otro.

## 2. Responsabilidades
1. Recibir las solicitudes validadas desde los routers de FastAPI.
2. Controlar la concurrencia hacia la API de modelos mediante un semáforo/cola asíncrona (`asyncio.Semaphore`).
3. Ejecutar `input_guard` antes de invocar cualquier subagente con texto del usuario.
4. Enrutar el flujo según el tipo de operación (`GENERATE`, `EVALUATE`, `HINT`) y reglas de negocio (`RN-01` a `RN-05`).
5. Validar toda salida de subagente con Pydantic V2 y ejecutar *Self-Healing* (`MAX_FORMAT_RETRIES = 2`) si hay errores de esquema (`RN-04`).
6. Aplicar `output_guard` antes de devolver feedback del Tutor al cliente.
7. Filtrar campos internos (`model_solution`, `critical_cases`) al construir respuestas públicas (`ExercisePublicSchema`).
8. Registrar cada paso en `TrazaAuditoria` (latencia, tokens, modelo usado, estado).

## 3. Qué NO debe hacer
- **No** delegar decisiones de flujo a un LLM.
- **No** pasar `model_solution` al Subagente Tutor Guía bajo ninguna circunstancia.
- **No** exponer excepciones crudas de Python o trazas de Gemini al estudiante.

## 4. Manejo de Fallos
- Error de validación Pydantic -> reintento automático con detalle del error (`MAX_FORMAT_RETRIES = 2`).
- HTTP `429` o timeout (`> 20.0 s`) -> delegado al puerto `LLMProvider` (backoff + conmutación a `gemini-3.1-flash-lite` / Groq).
- Agotamiento de reintentos -> registra `ERROR_SCHEMA` o `ERROR_429` en `TrazaAuditoria` y retorna error controlado HTTP `503`.
