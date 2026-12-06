"""Acceso del docente: solo quien tiene el código de docente entra al panel."""

import hashlib
import hmac
from typing import Optional
from uuid import UUID

from fastapi import Header, HTTPException, status

from src.config import get_settings


def _firma(teacher_id: str) -> str:
    clave = get_settings().teacher_access_code.encode()
    return hmac.new(clave, teacher_id.encode(), hashlib.sha256).hexdigest()[:40]


def make_teacher_token(teacher_id: UUID) -> str:
    """Token firmado: no se puede fabricar sin conocer el código de docente."""
    return f"{teacher_id}.{_firma(str(teacher_id))}"


def code_is_valid(code: str) -> bool:
    return hmac.compare_digest(code.strip().encode(), get_settings().teacher_access_code.encode())


def require_teacher(authorization: Optional[str] = Header(default=None)) -> UUID:
    """Dependencia de las rutas del panel docente."""
    token = (authorization or "").removeprefix("Bearer ").strip()
    teacher_id, _, firma = token.partition(".")
    if not firma or not hmac.compare_digest(firma, _firma(teacher_id)):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Inicia sesión como docente para ver este panel."
        )
    return UUID(teacher_id)
