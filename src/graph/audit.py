import uuid

from src.db.models import TrazaAuditoria
from src.db.traces import log_llm_result


def register_execution(db, exercise, action, elapsed_ms, calls=()):
    """Registra el paso de cada subagente (modelo, latencia, tokens) y el total del orquestador."""
    for agent, result in calls:
        log_llm_result(db, exercise.sesion_id, agent, result, commit=False)

    trace = TrazaAuditoria(
        session_id=exercise.sesion_id,
        step_id=f"orquestador-{uuid.uuid4().hex[:12]}",
        agente="orquestador",
        modelo_usado=None,
        latencia_ms=int(elapsed_ms),
        tokens_entrada=None,
        tokens_salida=None,
        estado="SUCCESS",
        detalle=f"Accion: {action}",
    )

    db.add(trace)