# 00 — Visión y Alcance

## 1. Problemática
En cursos universitarios masivos (más de 40 estudiantes por aula), el docente no puede dar retroalimentación personalizada en tiempo real durante las prácticas. Por otro lado, un chatbot genérico con un único prompt presenta dos fallas críticas:
1. Entrega la solución completa de inmediato, impidiendo que el estudiante razone.
2. Carece de rigor evaluativo al no aplicar una rúbrica estructurada ni validar casos críticos de forma sistemática.

## 2. Propuesta de Solución
**EduAgent** es un sistema multiagente de apoyo académico adaptativo donde un **Agente Principal (Orquestador)** determinista coordina mediante **LangGraph** a subagentes especializados:
- **Subagente Generador de Retos:** Crea ejercicios parametrizados por materia, tema y dificultad con una solución modelo oculta.
- **Subagente Verificador Lógico:** Evalúa la solución del estudiante (código, texto o foto de hoja manuscrita) frente a la solución modelo oculta y una rúbrica analítica (`50/30/20`).
- **Subagente Tutor Guía:** Entrega pistas socráticas progresivas (niveles 1, 2 y 3) sin tener acceso a la solución modelo.
- **Subagente Asistente de Estudio:** Conversa sobre cualquier materia en modo guía (o revela la respuesta solo bajo solicitud explícita en ejercicios libres) y puede derivar al Generador si el estudiante pide practicar.
- **Subagente Intérprete:** Normaliza materias y temas con errores de tipeo o abreviaturas y propone opciones ante ambigüedad.

## 3. Objetivos
- **OE1 (Agentes Especializados):** Separar generación, verificación y tutoría en subagentes independientes con contratos estrictos.
- **OE2 (Flujo Controlado):** Implementar un grafo de estados determinista con transiciones condicionales y checkpointing de sesión.
- **OE3 (Spec-Driven):** Usar OpenAPI, Pydantic V2 y JSON Schema como única fuente de verdad.
- **OE4 (Calidad Verificable):** Cumplir escenarios medibles de modificabilidad, confiabilidad, rendimiento y seguridad.

## 4. Dentro del Alcance (Versión Final)
- **Soporte multimateria:** Sesiones adaptadas a cualquier materia (ciencias, letras, idiomas, programación). Los alumnos eligen el curso que dicta su docente; lo escrito a mano se corrige con el intérprete y el progreso queda guardado por correo y curso.
- **Roles separados:** El estudiante entra con nombre y correo; el docente, además, con un código de docente y los cursos que enseña. El panel docente solo muestra a los alumnos de esos cursos.
- **Seguimiento del estudiante («Mi avance»):** Racha de días estudiando, nota promedio, gráfico de notas y temas practicados.
- **Generación parametrizada:** Ejercicios en 3 niveles de dificultad (`basico`, `intermedio`, `avanzado`) con casos de ejemplo visibles (en programación) y solución modelo interna.
- **Verificación lógica sin ejecución:** Análisis estático/semántico de código, texto o fotografía de hoja manuscrita mediante LLM (sin ejecutar programas en servidor).
- **Tutoría socrática multinivel y chat de estudio:** 3 niveles de pistas graduales en ejercicios evaluados sin revelar jamás la solución modelo, más un chat de estudio en modo guía con soporte opcional de captura de pantalla.
- **Adaptatividad de dificultad:** Ajuste automático del nivel sugerido según desempeño e intentos.
- **Trazabilidad y Panel Docente:** Registro de sesiones, intentos, evaluaciones, consumo/latencia; casos escalados para revisión humana (el comentario del docente le aparece al alumno), lista de alumnos con su avance y filtro por curso.
- **Persistencia:** Base de datos relacional SQLite (migrable a PostgreSQL vía SQLAlchemy/Alembic) y checkpoints de LangGraph (`SqliteSaver`).
- **Proveedores IA:** Google Gemini (`gemini-3.5-flash-lite` principal y `gemini-3.1-flash-lite` respaldo) con conmutación automática a Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` para visión y `meta-llama/llama-prompt-guard-2-86m` para guardia de entrada) detrás del puerto `LLMProvider`.

## 5. Fuera del Alcance
- **Calificación oficial definitiva:** El sistema es formativo; no registra notas en actas académicas sin intervención del docente.
- **Ejecución real de código:** Por seguridad y alcance del proyecto, el sistema **no compila ni ejecuta** código enviado por el estudiante. *Limitación declarada:* la validez sintáctica (`syntax_valid`) y la complejidad detectada (`detected_complexity`) provienen del análisis del LLM, no de un compilador ni profiler.
- **Audio, video y almacenamiento de imágenes:** Aunque el sistema evalúa fotografías de hojas manuscritas y capturas de pantalla en memoria durante la petición, **no procesa audio ni video** y **no almacena imágenes** en la base de datos.
- **Análisis de apuntes/PDFs externos:** No es un lector de documentos PDF del navegador.
