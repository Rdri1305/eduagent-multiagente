"""Ingreso del docente al panel y cursos que enseña."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.teacher_auth import code_is_valid, make_teacher_token, require_teacher
from src.db.cursos import catalogo, clave, nombre_canonico
from src.db.database import get_db
from src.db.models import Docente, Estudiante

router = APIRouter(prefix="/teachers", tags=["Audit"])
catalog_router = APIRouter(tags=["Sessions"])

MAX_CURSOS = 8


def _limpiar_cursos(cursos: list[str]) -> list[str]:
    limpios = [" ".join(c.split()) for c in cursos]
    if any(len(c) < 2 or len(c) > 80 for c in limpios):
        raise ValueError("Cada curso debe tener entre 2 y 80 caracteres.")
    return limpios


class TeacherCourses(BaseModel):
    courses: list[str] = Field(min_length=1, max_length=MAX_CURSOS)

    _validar = field_validator("courses")(lambda cls, v: _limpiar_cursos(v))


class TeacherLoginRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    access_code: str = Field(min_length=1, max_length=100)
    # Opcional para docentes que ya los registraron antes
    courses: list[str] = Field(default_factory=list, max_length=MAX_CURSOS)

    _validar = field_validator("courses")(lambda cls, v: _limpiar_cursos(v))


class TeacherProfile(BaseModel):
    teacher_id: UUID
    name: str
    email: str
    courses: list[str] = []


class TeacherLoginResponse(TeacherProfile):
    token: str


class CourseCatalog(BaseModel):
    courses: list[str]


def _guardar_cursos(db: Session, docente: Docente, cursos: list[str]) -> None:
    """Usa el nombre ya registrado de cada curso y quita repetidos."""
    elegidos: dict[str, str] = {}
    for curso in cursos:
        canonico = nombre_canonico(db, curso, solo_catalogo=True)
        elegidos.setdefault(clave(canonico), canonico)
    docente.cursos = list(elegidos.values())


def _perfil(docente: Docente) -> dict:
    return dict(
        teacher_id=docente.id,
        name=docente.nombre_completo,
        email=docente.correo_institucional,
        courses=list(docente.cursos or []),
    )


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
        docente = Docente(nombre_completo=payload.name.strip(), correo_institucional=email, cursos=[])
        db.add(docente)
    if payload.courses:
        _guardar_cursos(db, docente, payload.courses)
    db.commit()
    db.refresh(docente)
    return TeacherLoginResponse(**_perfil(docente), token=make_teacher_token(docente.id))


def _docente(db: Session, teacher_id: UUID) -> Docente:
    docente = db.get(Docente, teacher_id)
    if docente is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión como docente para ver este panel.")
    return docente


@router.get("/me", response_model=TeacherProfile)
def my_profile(db: Session = Depends(get_db), teacher_id: UUID = Depends(require_teacher)):
    return TeacherProfile(**_perfil(_docente(db, teacher_id)))


@router.put("/me/courses", response_model=TeacherProfile)
def update_my_courses(
    payload: TeacherCourses,
    db: Session = Depends(get_db),
    teacher_id: UUID = Depends(require_teacher),
):
    """Cambia los cursos que enseña el docente (y por tanto qué alumnos ve)."""
    docente = _docente(db, teacher_id)
    _guardar_cursos(db, docente, payload.courses)
    db.commit()
    db.refresh(docente)
    return TeacherProfile(**_perfil(docente))


@catalog_router.get("/courses", response_model=CourseCatalog)
def course_catalog(db: Session = Depends(get_db)):
    """Cursos que enseñan los docentes, para que el alumno elija el suyo."""
    return CourseCatalog(courses=catalogo(db))
