# Especificación Técnica (Spec-Driven) — EduAgent

**Proyecto:** EduAgent: Sistema Multiagente de Apoyo Académico Adaptativo  
**Grupo:** 5 | **Tema:** 1 (Agente de Apoyo Académico)  
**Curso:** Arquitectura y Evolución de Software — 2026-25  
**Alcance:** Cualquier materia (los cursos los registran los docentes)  

> Este directorio es la **Única Fuente de Verdad (SSOT)** para el desarrollo de EduAgent. Todo código, contrato Pydantic, endpoint FastAPI, grafo LangGraph y prueba automatizada debe implementarse contra estos documentos. Si el código y la especificación divergen, se actualiza primero la especificación.

---

## Estructura de `/specs`

| Archivo | Contenido |
| :--- | :--- |
| [`00-vision.md`](./00-vision.md) | Problema, objetivos, alcance, fuera de alcance y supuestos del MVP. |
| [`01-historias-usuario.md`](./01-historias-usuario.md) | Historias de usuario (`HU-01` a `HU-11`) con criterios de aceptación (Dado/Cuando/Entonces) y trazabilidad con RF/CU/RN. |
| [`02-reglas-negocio.md`](./02-reglas-negocio.md) | Reglas de negocio (`RN-01` a `RN-05`) incluyendo política anti-solución, pistas, rúbrica, validación y adaptatividad. |
| [`03-dominio.md`](./03-dominio.md) | Modelo de dominio, entidades, enumeraciones, relaciones y separación público/interno. |
| [`04-api-openapi.yaml`](./04-api-openapi.yaml) | Contrato OpenAPI 3.1 de los endpoints REST de FastAPI. |
| [`05-agentes/`](./05-agentes/) | Contratos Pydantic, responsabilidades, límites y manejo de fallos por agente (`orquestador.md`, `generador.md`, `verificador.md`, `tutor.md`, `asistente.md`, `interprete.md`). |
| [`06-grafo.md`](./06-grafo.md) | Definición del `StateGraph` de LangGraph: estado compartido (`TypedDict`), nodos, aristas condicionales y checkpointing. |
| [`07-seguridad-errores.md`](./07-seguridad-errores.md) | `input_guard`, `output_guard`, manejo de HTTP 429, timeouts, límites de reintentos y trazabilidad. |
| [`08-calidad-pruebas.md`](./08-calidad-pruebas.md) | Escenarios SEI de calidad, estrategia de pruebas (unitarias, integración, ataque, variabilidad LLM) y matriz de trazabilidad `R1–R10`. |
| [`09-decisiones.md`](./09-decisiones.md) | Registros de Decisiones Arquitectónicas (ADR) con alternativas evaluadas (`R10`). |

---

## Reparto del Trabajo para el Equipo (5 Integrantes)

1. **Integrante 1 (COMPLETADO — Base del Proyecto e Interfaz Modular):** Estructura Python, configuración, contratos Pydantic (`src/schemas/`), modelos SQLAlchemy/SQLite (`src/db/`), puerto `LLMProvider` + `GeminiProvider` (semáforo, timeout, fallback 429, Self-Healing), skeleton FastAPI (`GET /health`), interfaz web modular en `src/static/` (`http://127.0.0.1:8000/`) y 11 pruebas unitarias base.
2. **Integrante 2 — Generador + Sesiones/Retos + Trazas:** Subagente Generador (`05-agentes/generador.md`), helper `src/db/traces.py` (`TrazaAuditoria`), endpoints `POST /sessions` y `POST /sessions/{id}/exercises` (sin exponer `model_solution`) y sus pruebas unitarias.
3. **Integrante 3 — Verificador + Calibración + Panel Docente:** Subagente Verificador Chain-of-Thought (`05-agentes/verificador.md`), rúbrica `50/30/20`, dataset de 10 soluciones + variabilidad (`N=5`, temp `0.1`), endpoints `GET /audit` y `POST /audit/escalations/{id}/resolve` y sus pruebas.
4. **Integrante 4 — Tutor + Seguridad:** Subagente Tutor niveles 1–3 (`05-agentes/tutor.md`), `input_guard` y `output_guard` (`07-seguridad-errores.md`) y batería de 50 ataques jailbreak (`0%` fuga).
5. **Integrante 5 — Orquestador LangGraph + Ejecución (`/attempts`, `/hints`):** `StateGraph` en LangGraph (`06-grafo.md`, `RN-01/02/05`, `SqliteSaver`), endpoints `POST /exercises/{id}/attempts` y `POST /exercises/{id}/hints`, y pruebas de integración/carga (`429` y 30 hilos).
