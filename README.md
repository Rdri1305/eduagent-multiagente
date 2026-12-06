# EduAgent — Sistema Multiagente de Apoyo Académico Adaptativo

**Grupo 5 | Tema 1** — Arquitectura y Evolución de Software (2026-25)
**Alcance:** cualquier materia (matemática, física, programación, historia…)

EduAgent acompaña al alumno mientras estudia: un tutor que lo guía sin darle la respuesta,
ejercicios que se corrigen con nota sobre 20, pistas socráticas y un panel para que el docente
vea a los alumnos de sus cursos y ayude a quien se trabó.

## Qué hace

**Alumno**
- **Estudiar**: chat con un tutor en modo guía. Acepta imágenes y compartir pantalla, y puede proponer un ejercicio ("Ir al ejercicio").
- **Practicar**: ejercicios generados por IA, corregidos con la rúbrica 50/30/20 (nota sobre 20). Se puede responder escribiendo o con una foto de la hoja. Hasta 3 pistas progresivas; al 3.er fallo el caso pasa al docente.
- **Mi avance**: racha de días, nota promedio, gráfico de notas (línea de aprobado en 11) y temas dominados.
- Elige su curso de la lista de cursos de sus profesores, o lo escribe: los errores de tipeo se corrigen (`mate discrtw` → Matemática Discreta) y lo que no es un curso (`dd`) se rechaza.

**Docente** (entra con un código que los alumnos no tienen)
- Registra los cursos que enseña; el panel solo muestra a los alumnos de esos cursos, con filtro por curso.
- **Necesitan tu ayuda**: ejercicios fallados 3 veces, con la respuesta del alumno, para dejarle un comentario.
- **Tus alumnos**: ejercicios hechos y nota promedio de cada uno.
- **Qué hizo la IA**: traza de cada agente (modelo, latencia, resultado) y el **Motor de IA** (Automático / Solo Gemini / Solo Groq).

**Arquitectura**: un orquestador en LangGraph reparte el trabajo entre 5 subagentes
(Generador, Verificador, Tutor, Asistente e Intérprete), con barreras de seguridad de entrada y salida
(`input_guard`, `output_guard`) y respaldo automático Gemini → Groq.

## Probarlo rápido (Windows)

Descarga el proyecto, entra a la carpeta `probar` y haz doble clic en **`PROBAR.bat`**.
La guía paso a paso está en [probar/GUIA.md](probar/GUIA.md). La opción 3 abre la app sin IA (no necesita clave).

**Código de docente por defecto:** `DOCENTE-URP` (se cambia en `.env` con `TEACHER_ACCESS_CODE`).

## Instalación manual

```powershell
git clone https://github.com/Rdri1305/eduagent-multiagente.git
cd eduagent-multiagente
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env               # Linux/macOS: cp .env.example .env
```

Abre `.env` y completa:

| Variable | Para qué sirve |
| :--- | :--- |
| `GEMINI_API_KEY` | Clave de Google AI Studio (motor principal) |
| `GROQ_API_KEY` | Opcional: respaldo automático si Gemini falla por cuota o tráfico |
| `TEACHER_ACCESS_CODE` | Código para entrar al panel docente (por defecto `DOCENTE-URP`) |
| `PRIMARY_MODEL` / `FALLBACK_MODEL` | `gemini-3.5-flash-lite` / `gemini-3.1-flash-lite` |
| `GROQ_PRIMARY_MODEL` / `GROQ_FALLBACK_MODEL` / `GROQ_VISION_MODEL` | `openai/gpt-oss-120b` / `openai/gpt-oss-20b` / `qwen/qwen3.8-27b` |

`.env` está en `.gitignore`: nunca se sube a GitHub. Basta con una de las dos claves.

## Ejecución

```powershell
uvicorn src.main:app --reload
```

Desde la terminal de VS Code sin activar el entorno:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --port 8000
```

- Interfaz web: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Swagger (OpenAPI): `http://127.0.0.1:8000/docs`

Para la demo: primero entra como **Soy docente** y registra un curso; luego cierra sesión y entra como alumno eligiendo ese curso.

## Pruebas

```powershell
pytest -v
```

198 pruebas con mocks locales (no gastan cuota). Las de calibración contra la IA real están marcadas
`real_api` y excluidas por defecto (`pytest -m real_api -v -s`). Guía manual completa: [GUIA_DE_PRUEBAS.md](GUIA_DE_PRUEBAS.md).

## API principal (`/api/v1`)

| Método y ruta | Qué hace |
| :--- | :--- |
| `GET /health`, `POST /health/provider` | Estado de los motores de IA y selección manual |
| `POST /interpret` | Corrige el nombre de una materia o tema (`recognized=false` si no es un curso) |
| `GET /courses` | Cursos registrados por los docentes |
| `POST /sessions`, `GET /students/{id}/courses` | Iniciar o retomar una sesión; materias del alumno |
| `GET /sessions/{id}/history`, `GET /sessions/{id}/progress` | Historial y datos de **Mi avance** |
| `POST /sessions/{id}/chat` | Chat de estudio |
| `POST /sessions/{id}/exercises` | Generar ejercicio |
| `POST /exercises/{id}/attempts`, `POST /exercises/{id}/hints` | Enviar respuesta (texto o foto) y pedir pista |
| `POST /teachers/login`, `GET /teachers/me`, `PUT /teachers/me/courses` | Acceso docente y sus cursos |
| `GET /audit`, `POST /audit/escalations/{id}/resolve` | Panel docente (requiere token de docente) |

El contrato completo está en [specs/04-api-openapi.yaml](specs/04-api-openapi.yaml).

## Especificación (SSOT)

Arquitectura, historias de usuario, reglas de negocio, dominio, seguridad y decisiones (ADR) están en [`specs/`](./specs/README.md).

## Estructura del repositorio

| Carpeta / Archivo | Propósito |
| :--- | :--- |
| `src/api/` | Rutas FastAPI (sesiones, chat, ejercicios, progreso, docentes, auditoría) |
| `src/agents/` | Subagentes y barreras de seguridad (`guards.py`) |
| `src/graph/` | Orquestador LangGraph con `SqliteSaver` |
| `src/providers/` | Gemini, Groq, respaldo automático y control de cuota |
| `src/db/` | Modelos SQLite y catálogo de cursos (`cursos.py`) |
| `src/static/` | Interfaz web (JavaScript sin frameworks) |
| `specs/` | Especificación técnica: visión, historias, reglas, dominio, OpenAPI y ADRs |
| `tests/` | Pruebas unitarias, de integración, seguridad y calibración |
| `probar/` | `PROBAR.bat`, servidor simulado (`servidor_demo.py`) y guía rápida |
| `scripts/` | Medición de latencia y tokens con IA real (`medir_metricas.py`) |
| `docs/` | Diagramas, guías del equipo, entregas y notas del proyecto |
| `COMO_INSTALAR_Y_CORRER.txt` | Instalación paso a paso para otra PC |
| `GUIA_DE_PRUEBAS.md` | Guía de pruebas manuales por funcionalidad |
