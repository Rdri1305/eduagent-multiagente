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

## ADR-03: Gemini 3.5/3.1 Flash-Lite + Respaldo Groq (con Puerto `LLMProvider`)
- **Decisión:** Usar Google Gemini (`gemini-3.5-flash-lite` principal y `gemini-3.1-flash-lite` respaldo) y Groq (`openai/gpt-oss-120b` / `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` para visión y `meta-llama/llama-prompt-guard-2-86m` para guardia de entrada) detrás del puerto hexagonal `LLMProvider` mediante `FallbackProvider`.
- **Alternativas evaluadas:**
  - *Gemini 1.5 / 2.5 único proveedor:* Cuotas ajustadas en cuentas nuevas o indisponibilidad temporal por región/tier.
  - *GPT-4o-mini:* Modelo de pago (incumple restricción de API gratuita del curso).
  - *Solo Ollama local:* Requiere GPU/RAM local elevada en todos los equipos de prueba.
- **Justificación:** Mantiene costo cero en plan gratuito, aporta doble redundancia automática (Gemini -> Groq) con selector manual en `/health/provider` y desacopla la lógica pedagógica del proveedor.

## ADR-04: Verificación Lógica mediante LLM sin Ejecución de Código
- **Decisión:** Analizar el código del estudiante estática y semánticamente mediante el Subagente Verificador sin compilar ni ejecutar código arbitrario en el servidor.
- **Alternativas evaluadas:**
  - *Sandbox de ejecución (Docker/gVisor por envío):* Alta complejidad de infraestructura y riesgo de seguridad (RCE/DoS) para el plazo de 1 semana de desarrollo.
- **Justificación:** Reduce la superficie de ataque y viabiliza el MVP en semana 14, declarando explícitamente en `00-vision.md` que `syntax_valid` y `detected_complexity` son estimaciones del LLM.

## ADR-05: Alcance de Persistencia y UI (SQLite + SPA Modular Vanilla JS)
- **Decisión:** Implementar persistencia con SQLAlchemy sobre **SQLite** en local (migrable a PostgreSQL) y una interfaz web modular en Vanilla JS (`src/static/app/`) servida directamente por FastAPI con soporte de modo claro/oscuro, chat de estudio, captura de pantalla y subida de fotos.
- **Alternativas evaluadas:**
  - *Stack completo distribuido desde el día 1 (React complejo + PostgreSQL + Docker multi-contenedor).*
- **Justificación:** Asegura entregar un sistema funcional, probado, sin build step de frontend y fácil de ejecutar localmente (`PROBAR.bat`) sin sacrificar la calidad de los contratos ni las pruebas.

## ADR-06: Procesamiento Transitorio de Imágenes (Sin Persistencia Multimedia)
- **Decisión:** Aceptar imágenes en base64 (`png`/`jpeg`, máx. 4 MB) tanto en el chat de estudio (`ChatRequest.image`) como en los intentos de solución (`SubmitAttemptRequest.image`), pasándolas directamente al modelo multimodal en memoria sin guardarlas en SQLite ni en el estado de LangGraph.
- **Alternativas evaluadas:**
  - *Almacenar imágenes en disco/S3 o en columnas BLOB de SQLite:* Aumenta el peso de la base de datos y la complejidad de limpieza/privacidad.
- **Justificación:** Habilita la evaluación de resoluciones manuscritas y ayuda visual manteniendo SQLite ligero y sin retener capturas de pantalla del estudiante.

## ADR-07: Acceso Docente con Código Compartido y Token Firmado (sin Contraseñas)
- **Decisión:** El docente entra con nombre, correo y un **código de docente** que entrega la institución (`TEACHER_ACCESS_CODE`). El servidor devuelve un token firmado con HMAC-SHA256 que el navegador envía en `Authorization` a las rutas del panel.
- **Alternativas evaluadas:**
  - *Usuarios con contraseña y base de sesiones:* más seguro por persona, pero exige registro, recuperación de contraseña y almacenamiento de hashes, fuera del alcance del MVP.
  - *OAuth institucional (Google/Microsoft):* depende de credenciales externas que no controlamos.
- **Justificación:** Separa claramente los roles (un alumno no puede abrir el panel) con muy poco código, sin guardar secretos por usuario, y permite invalidar todos los accesos cambiando el código.

## ADR-08: Catálogo de Cursos Definido por los Docentes
- **Decisión:** Los cursos válidos son los que registran los docentes (`Docente.cursos`). El alumno elige de esa lista; si escribe el curso a mano, se normaliza contra el catálogo (comparación sin tildes ni mayúsculas, similitud ≥ 0.85 y mismo número de curso) y, si hace falta, con el agente Intérprete.
- **Alternativas evaluadas:**
  - *Texto libre sin normalizar:* generaba cursos duplicados o mal escritos (`"mate discrtw"`) que el docente nunca veía.
  - *Lista fija de cursos en el código:* no sirve para «cualquier materia».
- **Justificación:** Cada alumno queda asociado al curso correcto, el docente ve exactamente a sus alumnos y se sigue aceptando cualquier materia.
