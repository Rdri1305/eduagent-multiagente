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
    primary_model: str = "gemini-2.5-flash"
    fallback_model: str = "gemini-2.5-flash-lite"

    groq_api_key: str = ""
    groq_primary_model: str = "llama-3.3-70b-versatile"
    groq_fallback_model: str = "llama-3.1-8b-instant"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    llm_timeout_seconds: float = 4.0
    max_concurrent_llm: int = 5
    max_format_retries: int = 2

    database_url: str = "sqlite:///./eduagent.db"


@lru_cache
def get_settings() -> Settings:
    """Retorna la instancia cacheada de configuración."""
    return Settings()
