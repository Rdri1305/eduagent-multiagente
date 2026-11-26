# 09 — Registros de Decisiones Arquitectónicas (ADR — R10)

## ADR-01: LangGraph como Motor de Orquestación
- **Decisión:** Usar **LangGraph (`StateGraph`)** con estado tipado (`TypedDict`) y checkpointing.
- **Alternativas evaluadas:**
  - *CrewAI / AutoGen:* Orientados a conversación libre entre agentes, lo que dificulta garantizar transiciones deterministas y aislamiento estricto de `model_solution`.
  - *Funciones Python ad-hoc:* Menor soporte nativo para checkpointing y visualización de estados.
- **Justificación:** Permite modelar reglas de negocio estrictas (`RN-01`, `RN-02`) mediante aristas condicionales y auditar cada nodo de forma independiente.

## ADR-02: Orquestador Determinista vs. Orquestador basado en LLM
- **Decisión:** El **Orquestador es 100% determinista** (código/reglas sobre el estado); el LLM solo vive dentro de los subagentes.
- **Alternativas evaluadas:**
  - *Router LLM:* Un modelo decide qué subagente llamar en cada turno.
- **Justificación:** Un router LLM añade latencia innecesaria (perjudica `RNF-01 < 5 s`), consume cuota gratuita de API y puede ser manipulado para saltarse reglas pedagógicas (`RN-01`).

## ADR-03: Gemini 2.5 Flash + Flash-Lite (con Puerto `LLMProvider`)
- **Decisión:** Usar `gemini-2.5-flash` como modelo principal y `gemini-2.5-flash-lite` como respaldo ante HTTP `429`/timeout, detrás del puerto hexagonal `LLMProvider` (intercambiable con Ollama local).
- **Alternativas evaluadas:**
  - *Gemini 1.5 Flash:* Retirado (error 404).
  - *GPT-4o-mini:* Modelo de pago (incumple restricción de API gratuita del curso).
  - *Solo Ollama local:* Requiere GPU/RAM local elevada en todos los equipos de prueba.
- **Justificación:** Cumple costo cero en free tier, ofrece salida estructurada JSON nativa y mantiene desacoplada la lógica pedagógica del proveedor.

## ADR-04: Verificación Lógica mediante LLM sin Ejecución de Código
- **Decisión:** Analizar el código del estudiante estática y semánticamente mediante el Subagente Verificador sin compilar ni ejecutar código arbitrario en el servidor.
- **Alternativas evaluadas:**
  - *Sandbox de ejecución (Docker/gVisor por envío):* Alta complejidad de infraestructura y riesgo de seguridad (RCE/DoS) para el plazo de 1 semana de desarrollo.
- **Justificación:** Reduce la superficie de ataque y viabiliza el MVP en semana 14, declarando explícitamente en `00-vision.md` que `syntax_valid` y `detected_complexity` son estimaciones del LLM.

## ADR-05: Alcance MVP (SQLite + UI Mínima / CLI)
- **Decisión:** Implementar persistencia con SQLAlchemy sobre **SQLite** en local (migrable a PostgreSQL) y una interfaz web mínima o CLI conectada a FastAPI.
- **Alternativas evaluadas:**
  - *Stack completo distribuido desde el día 1 (React complejo + PostgreSQL + Docker multi-contenedor).*
- **Justificación:** Asegura entregar un sistema funcional, probado y trazable en la semana 14/15 sin sacrificar la calidad de los contratos ni las pruebas.
