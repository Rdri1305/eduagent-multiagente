# 00 — Visión y Alcance

## 1. Problemática
En cursos universitarios masivos (más de 40 estudiantes por aula), el docente no puede dar retroalimentación personalizada en tiempo real durante las prácticas. Por otro lado, un chatbot genérico con un único prompt presenta dos fallas críticas:
1. Entrega la solución completa de inmediato, impidiendo que el estudiante razone.
2. Carece de rigor evaluativo al no aplicar una rúbrica estructurada ni validar casos críticos de forma sistemática.

## 2. Propuesta de Solución
**EduAgent** es un sistema multiagente de apoyo académico adaptativo donde un **Agente Principal (Orquestador)** determinista coordina mediante **LangGraph** a tres subagentes especializados:
- **Subagente Generador de Retos:** Crea ejercicios parametrizados por tema y dificultad con una solución modelo oculta.
- **Subagente Verificador Lógico:** Evalúa la solución del estudiante frente a la solución modelo oculta y una rúbrica analítica (`50/30/20`).
- **Subagente Tutor Guía:** Entrega pistas socráticas progresivas (niveles 1, 2 y 3) sin tener acceso a la solución modelo.

## 3. Objetivos
- **OE1 (Agentes Especializados):** Separar generación, verificación y tutoría en subagentes independientes con contratos estrictos.
- **OE2 (Flujo Controlado):** Implementar un grafo de estados determinista con transiciones condicionales y checkpointing de sesión.
- **OE3 (Spec-Driven):** Usar OpenAPI, Pydantic V2 y JSON Schema como única fuente de verdad.
- **OE4 (Calidad Verificable):** Cumplir escenarios medibles de modificabilidad, confiabilidad, rendimiento y seguridad.

## 4. Dentro del Alcance (MVP — Semana 14/15)
- **Curso piloto:** *Estructuras de Datos* (ej. Árboles Binarios, Listas Enlazadas, Pilas/Colas, Grafos).
- **Generación parametrizada:** Ejercicios en 3 niveles de dificultad (`basico`, `intermedio`, `avanzado`) con casos de ejemplo y solución modelo interna.
- **Verificación lógica sin ejecución:** Análisis estático/semántico del código o pseudocódigo mediante LLM (sin ejecutar programas en servidor).
- **Tutoría socrática multinivel:** 3 niveles de pistas graduales, sin revelar jamás la solución modelo.
- **Adaptatividad de dificultad:** Ajuste automático del nivel sugerido según desempeño e intentos.
- **Trazabilidad y Panel Docente:** Registro de sesiones, intentos, evaluaciones, consumo/latencia y consulta de casos escalados para revisión humana del docente.
- **Persistencia MVP:** Base de datos relacional SQLite (migrable a PostgreSQL vía SQLAlchemy/Alembic).
- **Proveedor IA MVP:** Google Gemini 2.5 Flash como principal y Gemini 2.5 Flash-Lite como respaldo ante errores HTTP 429/timeout (con puerto `LLMProvider` listo para Ollama local).

## 5. Fuera del Alcance
- **Calificación oficial definitiva:** El sistema es formativo; no registra notas en actas académicas sin intervención del docente.
- **Ejecución real de código:** Por seguridad y alcance del MVP, el sistema **no compila ni ejecuta** código enviado por el estudiante. *Limitación declarada:* la validez sintáctica (`syntax_valid`) y la complejidad detectada (`detected_complexity`) provienen del análisis del LLM, no de un compilador ni profiler.
- **Evaluación multimedia:** No analiza imágenes, diagramas dibujados, audio ni video.
- **Múltiples asignaturas simultáneas:** El banco conceptual y prompts se centran en *Estructuras de Datos*.
- **Análisis de apuntes/PDFs externos:** No es un chatbot lector de documentos del navegador.
