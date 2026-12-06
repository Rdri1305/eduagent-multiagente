# EDUAGENT - Entrega Integrante 5

## Rama de desarrollo

feat/grafo-ejecucion

## Funcionalidades implementadas

- Definición del estado EduAgentState.
- Orquestador multiagente mediante LangGraph.
- Transiciones condicionales y deterministas.
- Control de intentos y pistas.
- Escalamiento al docente.
- Adaptación del nivel de dificultad.
- Persistencia del estado mediante SQLiteSaver.
- Implementación de la lógica de los endpoints /attempts y /hints.
- Persistencia de intentos, evaluaciones y feedback.
- Registro de auditoría de ejecuciones exitosas del orquestador.

## Resultados de las pruebas

- 11 pruebas originales aprobadas.
- 6 pruebas de integración aprobadas.
- 6 pruebas de endpoints y auditoría aprobadas.
- Total: 23 pruebas aprobadas.

## Prueba de concurrencia

- Solicitudes simuladas: 30.
- Solicitudes exitosas: 30.
- Solicitudes fallidas: 0.
- Tasa de éxito: 100%.
- Solicitudes recuperadas mediante modelo de respaldo: 6.

## Consideraciones de integración

Las pruebas se realizaron utilizando agentes simulados y bases de datos temporales.

Queda pendiente la conexión definitiva con los agentes reales y los mecanismos de seguridad cuando se incorporen las ramas de los demás integrantes.

Los endpoints devuelven HTTP 503 mientras no estén configurados los agentes reales.

La prueba de concurrencia verifica la recuperación del proveedor LLM ante errores 429 simulados, no la concurrencia HTTP completa.

Queda pendiente integrar las trazas individuales de los agentes y validar la seguridad y concurrencia del sistema completo.