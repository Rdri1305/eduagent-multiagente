# Diagrama de Contexto

![Diagrama de Contexto de EduAgent](01-contexto.png)

El diagrama muestra a EduAgent como una sola caja, con las personas que lo usan y los
servicios externos que necesita.

- **Estudiante:** estudia cualquier materia. Chatea con el tutor, pide ejercicios y pistas, y
  envía sus respuestas escritas o en foto.
- **Docente:** entra con un código de docente, registra los cursos que enseña y solo ve a los
  alumnos de esos cursos. Atiende los casos escalados (3 intentos fallidos) y revisa qué hizo la IA.
- **Google Gemini:** modelo de IA principal (`gemini-3.5-flash-lite`). Genera y corrige ejercicios,
  da pistas, conversa y lee fotos.
- **Groq:** responde si Gemini falla o si no hay clave de Gemini (`gpt-oss-120b`, y `qwen3.8-27b`
  para fotos). También revisa si el alumno intenta manipular a la IA (`llama-prompt-guard-2-86m`).
- **SQLite:** no es un sistema externo. Es un archivo dentro de EduAgent y se dibuja para
  mostrar dónde quedan las cuentas, los cursos, los ejercicios y las trazas.

**Decisiones que se ven aquí:**
- EduAgent depende de dos proveedores de IA, no de uno. Si uno se satura, el otro responde.
  Esto favorece la **confiabilidad**.
- El docente entra por un camino distinto, con un código y un token firmado. Esto favorece la
  **seguridad**: un alumno no puede abrir el panel.

La explicación completa y la evidencia están en
[`docs/entregas/ENTREGA_INTEGRANTE_2.md`](../entregas/ENTREGA_INTEGRANTE_2.md).
