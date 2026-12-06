# Diagrama de Contexto

![Diagrama de Contexto de EduAgent](01-contexto.png)

El diagrama muestra a EduAgent como una sola caja, con las personas que lo usan y los
servicios externos que necesita.

- **Estudiante:** pide ejercicios y pistas, y envía su código.
- **Docente:** consulta métricas y revisa los casos escalados (3 intentos fallidos).
- **Google Gemini:** modelo de IA principal.
- **Groq:** responde si Gemini falla o si no hay clave de Gemini. También revisa si el
  estudiante intenta manipular a la IA.
- **SQLite:** no es un sistema externo. Es un archivo dentro de EduAgent y se dibuja para
  mostrar dónde quedan los datos y las trazas.

**Decisión que se ve aquí:** EduAgent depende de dos proveedores de IA, no de uno. Si uno
se satura, el otro responde. Esto favorece la **confiabilidad**.
