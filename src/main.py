"""Punto de entrada de la aplicación FastAPI para EduAgent."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.api.routes_audit import router as audit_router
from src.api.routes_chat import router as chat_router
from src.api.routes_exercises import router as exercises_router
from src.api.routes_health import router as health_router
from src.api.routes_interpret import router as interpret_router
from src.api.routes_progreso import router as progreso_router
from src.api.routes_sessions import router as sessions_router
from src.api.routes_teachers import catalog_router, router as teachers_router
from src.config import get_settings
from src.db.database import init_db


class FreshStaticFiles(StaticFiles):
    """Hace que el navegador revise si hay una versión nueva de la interfaz."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa la base de datos al arrancar la aplicación."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Construye y configura la instancia de FastAPI."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(sessions_router, prefix=settings.api_prefix)
    app.include_router(interpret_router, prefix=settings.api_prefix)
    app.include_router(progreso_router, prefix=settings.api_prefix)
    app.include_router(chat_router, prefix=settings.api_prefix)
    app.include_router(exercises_router, prefix=settings.api_prefix)
    app.include_router(audit_router, prefix=settings.api_prefix)
    app.include_router(teachers_router, prefix=settings.api_prefix)
    app.include_router(catalog_router, prefix=settings.api_prefix)

    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.exists():
        app.mount("/", FreshStaticFiles(directory=str(static_dir), html=True), name="static")
    return app


app = create_app()
