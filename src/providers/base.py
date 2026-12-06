"""Definición del puerto LLMProvider (Arquitectura Hexagonal)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Generic, Optional, Type, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMUpstreamError(Exception):
    """Error controlado cuando los proveedores IA fallan tras reintentos y fallback."""

    def __init__(self, message: str, error_code: str = "UPSTREAM_UNAVAILABLE") -> None:
        super().__init__(message)
        self.error_code = error_code


@dataclass
class LLMResult(Generic[T]):
    """Resultado estructurado de una llamada al proveedor IA con metadatos de traza."""

    parsed: T
    model_used: str
    latency_ms: int
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    used_fallback: bool = False
    format_retries: int = 0


class LLMProvider(ABC):
    """Puerto abstracto para proveedores de modelos de lenguaje."""

    @abstractmethod
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        image: Optional[str] = None,
    ) -> LLMResult[T]:
        """Genera una respuesta validada contra un esquema Pydantic.

        `image` es una captura opcional como data URL ("data:image/jpeg;base64,...").
        """
