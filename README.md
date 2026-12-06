# EduAgent — Sistema Multiagente de Apoyo Académico Adaptativo

**Grupo 5 | Tema 1** — Arquitectura y Evolución de Software (2026-25)  
**Curso Piloto:** Estructuras de Datos  

## Probarlo rápido (Windows)

Descarga el proyecto, entra a la carpeta `probar` y haz doble clic en **`PROBAR.bat`**.
La guía paso a paso está en [probar/GUIA.md](probar/GUIA.md).

## Especificación (SSOT)
Toda la arquitectura, contratos, reglas de negocio y criterios de prueba están en [`specs/`](./specs/README.md).

## Instalación rápida (Local)

```bash
# 1. Crear y activar entorno virtual
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno
copy .env.example .env
# Editar .env y colocar GEMINI_API_KEY
```

## Ejecución del servidor

```bash
uvicorn src.main:app --reload
```

- Interfaz web modular: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Documentación OpenAPI (Swagger): `http://127.0.0.1:8000/docs`

## Pruebas

```bash
pytest -v
```
