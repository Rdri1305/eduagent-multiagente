# 03 — Modelo de Dominio

## 1. Enumeraciones

- **`Dificultad`:** `basico` | `intermedio` | `avanzado`
- **`EstadoSesion`:** `ACTIVE` | `FINISHED`
- **`EstadoEjercicio`:** `ACTIVE` | `SOLVED` | `ESCALATED` | `REVIEWED_BY_TEACHER`
- **`CategoriaError`:** `NONE` | `SYNTAX_ERROR` | `LOGIC_BOUNDARY` | `COMPLEXITY_SUBOPTIMAL` | `INCOMPLETE_SOLUTION`
- **`EstadoTraza`:** `SUCCESS` | `RETRY_FORMAT` | `FALLBACK_MODEL` | `REJECTED_GUARD` | `ERROR_TIMEOUT` | `ERROR_429` | `ERROR_SCHEMA`

---

## 2. Entidades Conceptuales y Tablas (SQLAlchemy)

### `Estudiante`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `nombre_completo` | `String(120)` | Nombre del alumno |
| `correo_institucional` | `String(150)` (Unique) | Correo universitario |
| `nivel_habilidad` | `Dificultad` | Nivel inicial/actual (`basico` por defecto) |

### `Docente`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `nombre_completo` | `String(120)` | Nombre del docente |
| `correo_institucional` | `String(150)` (Unique) | Correo universitario (no puede ser también el de un `Estudiante`) |
| `cursos` | `JSON` (`list[str]`) | Cursos que enseña (máx. 8). Forman el catálogo de cursos y limitan qué alumnos ve en el panel |

> **Nombres de curso (`src/db/cursos.py`):** dos cursos son el mismo si coinciden sin mayúsculas, tildes ni espacios de más. Al crear una sesión, el curso se guarda con el nombre ya registrado más parecido (`difflib`, similitud ≥ 0.85), salvo que cambie el número del curso (`Física I` ≠ `Física II`).

### `SesionAprendizaje`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador de sesión (usado también como `thread_id` en LangGraph) |
| `estudiante_id` | `UUID` (FK -> `Estudiante`) | Dueño de la sesión |
| `curso` | `String(80)` | Materia de estudio (por defecto `"Estructuras de Datos"`) |
| `dificultad_actual` | `Dificultad` | Actualizada por `RN-05` |
| `estado` | `EstadoSesion` | `ACTIVE` \| `FINISHED` |
| `fecha_inicio` | `DateTime(UTC)` | Timestamp de creación |
| `intentos_totales` | `Int` | Contador acumulado |

### `Ejercicio`
| Campo | Tipo | Visibilidad | Notas |
| :--- | :--- | :--- | :--- |
| `id` | `String(32)` (PK) | Pública | Ej. `EX-TREE-01` o UUID |
| `sesion_id` | `UUID` (FK -> `SesionAprendizaje`) | Pública | Sesión contenedora |
| `tema` | `String(100)` | Pública | Ej. `"Árboles Binarios"` |
| `dificultad` | `Dificultad` | Pública | `basico` \| `intermedio` \| `avanzado` |
| `enunciado` | `Text` | Pública | Enunciado en Markdown |
| `restricciones` | `JSON[List[String]]` | Pública | Ej. `["N <= 10^5", "Tiempo O(N)"]` |
| `sample_cases` | `JSON[List[SampleCase]]` | Pública | Casos de entrada/salida visibles |
| `key_concepts` | `JSON[List[String]]` | Interna / Tutor | Conceptos clave para guiar pistas |
| `critical_cases` | `JSON[List[String]]` | **Interna (solo Verificador)** | Casos borde ocultos |
| `solucion_modelo` | `Text` | **Interna (nunca al cliente ni al Tutor)** | Referencia para el Verificador |
| `hints_given` | `Int` | Pública | `0..3` (`RN-02`) |
| `attempts_count` | `Int` | Pública | `0..3` (`RN-01`) |
| `estado` | `EstadoEjercicio` | Pública | `ACTIVE` \| `SOLVED` \| `ESCALATED` \| `REVIEWED_BY_TEACHER` |
| `nota_docente` | `Text` (nullable) | Pública | Comentario tras revisión humana |
| `fecha_creacion` | `DateTime(UTC)` (nullable) | Pública | Marca temporal de creación (para ordenar historial) |

### `IntentoEntrega`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `ejercicio_id` | `UUID/String` (FK -> `Ejercicio`) | Ejercicio evaluado |
| `numero_intento` | `Int` | `1..3` |
| `codigo_fuente` | `Text` | Código enviado por el estudiante |
| `fecha_envio` | `DateTime(UTC)` | Timestamp |

### `EvaluacionAnalitica` y `Rubrica`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `intento_id` | `UUID` (FK -> `IntentoEntrega`) | Relación 1:1 con `IntentoEntrega` |
| `puntaje_total` | `Float` (`0.0–100.0`) | Suma de los 3 criterios (`RN-03`) |
| `rubrica_accuracy` | `Float` (`0.0–50.0`) | Exactitud (50%) |
| `rubrica_reasoning` | `Float` (`0.0–30.0`) | Razonamiento/Eficiencia (30%) |
| `rubrica_clarity` | `Float` (`0.0–20.0`) | Claridad (20%) |
| `es_correcto` | `Boolean` | Resultado según umbral `RN-03` |
| `syntax_valid` | `Boolean` | Estimado por Verificador LLM |
| `diagnostico_error` | `Text` | Resumen técnico del fallo o acierto |
| `failed_edge_cases` | `JSON[List[String]]` | Casos críticos fallidos |
| `complejidad_detectada` | `String(40)` | Ej. `"O(N^2)"` |
| `categoria_error` | `CategoriaError` | Clasificación estructurada |

### `FeedbackPedagogico`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `ejercicio_id` | `String` (FK -> `Ejercicio`) | Ejercicio asociado |
| `intento_id` | `UUID` (FK nullable) | `null` si fue pedido vía `POST /hints` |
| `nivel_pista` | `Int` (`1`, `2`, `3`) | Nivel entregado |
| `pregunta_socratica` | `Text` | Pregunta guía para el alumno |
| `explicacion_pedagogica` | `Text` | Pista sin código solución |
| `temas_repaso` | `JSON[List[String]]` | Lecturas/temas recomendados |

### `MensajeChat`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `Int` (PK autoincremental) | Identificador secuencial del mensaje |
| `sesion_id` | `UUID` (FK -> `SesionAprendizaje`) | Sesión a la que pertenece |
| `rol` | `String(20)` | `"estudiante"` \| `"asistente"` |
| `contenido` | `Text` | Texto del mensaje (nunca guarda imágenes) |
| `fecha` | `DateTime(UTC)` | Marca temporal |

### `TrazaAuditoria`
| Campo | Tipo | Notas |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Identificador único |
| `session_id` | `UUID` | Sesión asociada |
| `step_id` | `String(64)` | Identificador del paso en el grafo |
| `agente` | `String(40)` | `orquestador` \| `input_guard` \| `generador` \| `verificador` \| `tutor` \| `output_guard` \| `asistente` |
| `modelo_usado` | `String(60)` (nullable) | Ej. `gemini-3.5-flash-lite`, `openai/gpt-oss-120b` |
| `latencia_ms` | `Int` | Duración en milisegundos |
| `tokens_entrada` | `Int` (nullable) | Tokens prompt |
| `tokens_salida` | `Int` (nullable) | Tokens completion |
| `estado` | `EstadoTraza` | Resultado del paso |
| `detalle` | `Text` (nullable) | Error o nota de fallback |
| `timestamp` | `DateTime(UTC)` | Marca temporal |

---

## 3. Relaciones Clave
- `Estudiante` `1` ── `*` `SesionAprendizaje`
- `SesionAprendizaje` `1` ── `*` `Ejercicio`
- `Ejercicio` `1` ── `*` `IntentoEntrega`
- `IntentoEntrega` `1` ── `1` `EvaluacionAnalitica`
- `EvaluacionAnalitica` `0..1` ── `1` `FeedbackPedagogico` (también puede generarse sin intento previo vía `/hints`)
- `SesionAprendizaje` `1` ── `*` `MensajeChat`
- `SesionAprendizaje` `1` ── `*` `TrazaAuditoria`
- `Docente` revisa `Ejercicio` en estado `ESCALATED`
