"""Modelos ORM de dominio según specs/03-dominio.md."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Estudiante(Base):
    __tablename__ = "estudiantes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre_completo: Mapped[str] = mapped_column(String(120), nullable=False)
    correo_institucional: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False
    )
    nivel_habilidad: Mapped[str] = mapped_column(
        String(20), default="basico", nullable=False
    )

    sesiones: Mapped[list["SesionAprendizaje"]] = relationship(
        back_populates="estudiante", cascade="all, delete-orphan"
    )


class Docente(Base):
    __tablename__ = "docentes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre_completo: Mapped[str] = mapped_column(String(120), nullable=False)
    correo_institucional: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False
    )
    # Cursos que enseña: el panel solo muestra a los alumnos de estos cursos
    cursos: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class SesionAprendizaje(Base):
    __tablename__ = "sesiones_aprendizaje"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    estudiante_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("estudiantes.id"), nullable=False
    )
    curso: Mapped[str] = mapped_column(
        String(80), default="Estructuras de Datos", nullable=False
    )
    dificultad_actual: Mapped[str] = mapped_column(
        String(20), default="basico", nullable=False
    )
    estado: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)
    fecha_inicio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
    intentos_totales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    estudiante: Mapped["Estudiante"] = relationship(back_populates="sesiones")
    ejercicios: Mapped[list["Ejercicio"]] = relationship(
        back_populates="sesion",
        cascade="all, delete-orphan",
        order_by="Ejercicio.fecha_creacion",
    )


class Ejercicio(Base):
    __tablename__ = "ejercicios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sesion_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sesiones_aprendizaje.id"), nullable=False
    )
    tema: Mapped[str] = mapped_column(String(100), nullable=False)
    dificultad: Mapped[str] = mapped_column(String(20), nullable=False)
    enunciado: Mapped[str] = mapped_column(Text, nullable=False)
    restricciones: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    sample_cases: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    key_concepts: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    critical_cases: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    solucion_modelo: Mapped[str] = mapped_column(Text, nullable=False)
    hints_given: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estado: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    nota_docente: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fecha_creacion: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=True
    )

    sesion: Mapped["SesionAprendizaje"] = relationship(back_populates="ejercicios")
    intentos: Mapped[list["IntentoEntrega"]] = relationship(
        back_populates="ejercicio", cascade="all, delete-orphan"
    )
    feedbacks: Mapped[list["FeedbackPedagogico"]] = relationship(
        back_populates="ejercicio", cascade="all, delete-orphan"
    )


class IntentoEntrega(Base):
    __tablename__ = "intentos_entrega"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ejercicio_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("ejercicios.id"), nullable=False
    )
    numero_intento: Mapped[int] = mapped_column(Integer, nullable=False)
    codigo_fuente: Mapped[str] = mapped_column(Text, nullable=False)
    fecha_envio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )

    ejercicio: Mapped["Ejercicio"] = relationship(back_populates="intentos")
    evaluacion: Mapped[Optional["EvaluacionAnalitica"]] = relationship(
        back_populates="intento", uselist=False, cascade="all, delete-orphan"
    )


class EvaluacionAnalitica(Base):
    __tablename__ = "evaluaciones_analiticas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    intento_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("intentos_entrega.id"), unique=True, nullable=False
    )
    puntaje_total: Mapped[float] = mapped_column(Float, nullable=False)
    rubrica_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    rubrica_reasoning: Mapped[float] = mapped_column(Float, nullable=False)
    rubrica_clarity: Mapped[float] = mapped_column(Float, nullable=False)
    es_correcto: Mapped[bool] = mapped_column(Boolean, nullable=False)
    syntax_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    diagnostico_error: Mapped[str] = mapped_column(Text, nullable=False)
    failed_edge_cases: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    complejidad_detectada: Mapped[str] = mapped_column(String(40), nullable=False)
    categoria_error: Mapped[str] = mapped_column(String(40), nullable=False)

    intento: Mapped["IntentoEntrega"] = relationship(back_populates="evaluacion")


class FeedbackPedagogico(Base):
    __tablename__ = "feedbacks_pedagogicos"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ejercicio_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("ejercicios.id"), nullable=False
    )
    intento_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("intentos_entrega.id"), nullable=True
    )
    nivel_pista: Mapped[int] = mapped_column(Integer, nullable=False)
    pregunta_socratica: Mapped[str] = mapped_column(Text, nullable=False)
    explicacion_pedagogica: Mapped[str] = mapped_column(Text, nullable=False)
    temas_repaso: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    ejercicio: Mapped["Ejercicio"] = relationship(back_populates="feedbacks")


class MensajeChat(Base):
    """Conversación con el Asistente de Estudio (solo texto, sin capturas)."""

    __tablename__ = "mensajes_chat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sesion_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sesiones_aprendizaje.id"), nullable=False
    )
    rol: Mapped[str] = mapped_column(String(20), nullable=False)
    contenido: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )


class TrazaAuditoria(Base):
    __tablename__ = "trazas_auditoria"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    agente: Mapped[str] = mapped_column(String(40), nullable=False)
    modelo_usado: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    latencia_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    tokens_entrada: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tokens_salida: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estado: Mapped[str] = mapped_column(String(30), nullable=False)
    detalle: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
