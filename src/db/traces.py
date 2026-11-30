"""Helper compartido para registrar pasos en TrazaAuditoria (specs/07 §3, R8).

Todos los endpoints y nodos del grafo deben usar `log_trace` en lugar de crear
`TrazaAuditoria` a mano, para que el formato de las trazas sea uniforme.
"""

import uuid
from typing import Optional

from sqlalchemy.orm import Session

from src.db.models import TrazaAuditoria
from src.providers.base import LLMResult
from src.schemas.common import TraceStatus


def log_trace(
    db: Session,
    session_id: uuid.UUID,
    step_id: str,
    agente: str,
    modelo_usado: Optional[str],
    latencia_ms: int,
    tokens_in: Optional[int],
    tokens_out: Optional[int],
    estado: TraceStatus,
    detalle: Optional[str] = None,
    commit: bool = True,
) -> TrazaAuditoria:
    """Registra un paso de ejecución en TrazaAuditoria.

    Con `commit=False` solo agrega la traza a la sesión de BD, para que el
    llamador la confirme junto con otros cambios en una sola transacción.
    """
    traza = TrazaAuditoria(
        session_id=session_id,
        step_id=step_id,
        agente=agente,
        modelo_usado=modelo_usado,
        latencia_ms=max(int(latencia_ms), 0),
        tokens_entrada=tokens_in,
        tokens_salida=tokens_out,
        estado=estado,
        detalle=detalle,
    )
    db.add(traza)
    if commit:
        db.commit()
    return traza


def trace_status_from_result(result: LLMResult) -> TraceStatus:
    """Deriva el estado de traza a partir de los metadatos de una llamada LLM exitosa."""
    if result.used_fallback:
        return "FALLBACK_MODEL"
    if result.format_retries > 0:
        return "RETRY_FORMAT"
    return "SUCCESS"


def log_llm_result(
    db: Session,
    session_id: uuid.UUID,
    agente: str,
    result: LLMResult,
    step_id: Optional[str] = None,
    detalle: Optional[str] = None,
    commit: bool = True,
) -> TrazaAuditoria:
    """Atajo para registrar una llamada LLM exitosa con sus metadatos."""
    extra = f"format_retries={result.format_retries}; used_fallback={result.used_fallback}"
    return log_trace(
        db,
        session_id=session_id,
        step_id=step_id or f"{agente}-{uuid.uuid4().hex[:12]}",
        agente=agente,
        modelo_usado=result.model_used,
        latencia_ms=result.latency_ms,
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        estado=trace_status_from_result(result),
        detalle=f"{detalle}; {extra}" if detalle else extra,
        commit=commit,
    )
