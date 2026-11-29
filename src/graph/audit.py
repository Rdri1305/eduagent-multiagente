import uuid

from src.db.models import TrazaAuditoria


def register_execution(db, exercise, action, elapsed_ms):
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