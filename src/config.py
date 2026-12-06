"""Configuración centralizada de EduAgent mediante variables de entorno."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de configuración de la aplicación."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "EduAgent API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    gemini_api_key: str = ""
    primary_model: str = "gemini-3.5-flash-lite"
    fallback_model: str = "gemini-3.1-flash-lite"

    groq_api_key: str = ""
    groq_primary_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str = "openai/gpt-oss-20b"
    groq_vision_model: str = "qwen/qwen3.8-27b"
    groq_guard_model: str = "meta-llama/llama-prompt-guard-2-86m"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    enable_llm_input_guard: bool = True

    llm_timeout_seconds: float = 20.0
    max_concurrent_llm: int = 5
    max_format_retries: int = 2

    database_url: str = "sqlite:///./eduagent.db"

    # Código que el profesor escribe para entrar al panel docente (cámbialo en .env)
    teacher_access_code: str = "DOCENTE-URP"


@lru_cache
def get_settings() -> Settings:
    """Retorna la instancia cacheada de configuración."""
    return Settings()
