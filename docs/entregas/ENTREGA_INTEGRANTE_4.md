# EDUAGENT - Entrega Integrante 4

## Rama de desarrollo

feat/tutor-seguridad

## Funcionalidades implementadas

- Diseño del Diagrama UML 3 — Secuencia (flujo correcto y fallback HTTP 429 hacia modelo secundario / Groq).
- Implementación del Subagente Tutor con soporte para 3 niveles de pistas socráticas progresivas.
- Implementación de barreras de seguridad (`input_guard` y `output_guard`).
- Aislamiento estricto de la `model_solution` para evitar fugas de la respuesta correcta.
- Detección de prompt injection y captura de bloqueo HTTP 400 en la interfaz web.

## Resultados de las pruebas

- 3 pruebas de niveles de tutor (1, 2 y 3) aprobadas.
- 1 prueba combinada de bypass y límites (longitud y topic) aprobada.
- 50 pruebas paramétricas de ataques a `input_guard` aprobadas.
- 50 pruebas paramétricas de ataques a `output_guard` aprobadas.
- Total: 104 pruebas aprobadas (104 passed).
![104 pruebas pasando](image.png)

## Prueba de seguridad (Ataques)

- Ataques simulados (prompt injection y jailbreak): 100.
- Ataques bloqueados exitosamente: 100.
- Fugas de la solución modelo: 0.
- Tasa de bloqueo: 100%.
- Generación correcta de error HTTP 400 en la API.
![Bloqueo de ataques](image-1.png)

## Consideraciones de integración

Las pruebas se realizaron utilizando proveedores simulados (mocks) para validar la seguridad sin consumir cuota de los LLM reales.

El sistema de seguridad rechaza las peticiones maliciosas (HTTP 400) antes de que alcancen a los modelos de lenguaje, optimizando el consumo.