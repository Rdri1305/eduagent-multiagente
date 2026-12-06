"""Ingreso del docente al panel."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.teacher_auth import code_is_valid, make_teacher_token
from src.db.database import get_db
from src.db.models import Docente, Estudiante

router = APIRouter(prefix="/teachers", tags=["Audit"])


class TeacherLoginRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    access_code: str = Field(min_length=1, max_length=100)


class TeacherLoginResponse(BaseModel):
    teacher_id: UUID
    name: str
    email: str
    token: str


@router.post("/login", response_model=TeacherLoginResponse)
def teacher_login(payload: TeacherLoginRequest, db: Session = Depends(get_db)):
    """Entra con el código de docente; busca o crea al docente por su correo."""
    if not code_is_valid(payload.access_code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "El código de docente no es correcto.")
    email = str(payload.email).lower()
    if db.scalar(select(Estudiante).where(Estudiante.correo_institucional == email)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ese correo ya está registrado como estudiante. Usa otro correo para entrar como docente.",
        )
    docente = db.scalar(select(Docente).where(Docente.correo_institucional == email))
    if docente is None:
        docente = Docente(nombre_completo=payload.name.strip(), correo_institucional=email)
        db.add(docente)
        db.commit()
        db.refresh(docente)
    return TeacherLoginResponse(
        teacher_id=docente.id,
        name=docente.nombre_completo,
        email=docente.correo_institucional,
        token=make_teacher_token(docente.id),
    )
