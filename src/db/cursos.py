"""Nombres de cursos: un mismo curso se guarda siempre con el mismo nombre.

Los docentes registran los cursos que enseñan; ese es el catálogo. Cuando un alumno
escribe su curso, se usa el nombre del catálogo si coincide ("matematica discreta",
"Matemática  Discreta" o "Matematica Discrta" -> "Matemática Discreta").
"""

import difflib
import re
import unicodedata

from sqlalchemy.orm import Session

from src.db.models import Docente, SesionAprendizaje

PARECIDO_MINIMO = 0.85


def clave(texto: str) -> str:
    """Clave para comparar cursos sin mayúsculas, tildes ni espacios de más."""
    sin_tildes = unicodedata.normalize("NFKD", (texto or "").strip().casefold())
    return " ".join("".join(c for c in sin_tildes if not unicodedata.combining(c)).split())


def catalogo(db: Session) -> list[str]:
    """Cursos que enseñan los docentes, sin repetir, en orden alfabético."""
    vistos: dict[str, str] = {}
    for docente in db.query(Docente).all():
        for curso in docente.cursos or []:
            vistos.setdefault(clave(curso), curso)
    return sorted(vistos.values(), key=clave)


def nombre_canonico(db: Session, nombre: str, *, solo_catalogo: bool = False) -> str:
    """Devuelve el nombre ya registrado del curso, si existe uno igual o casi igual."""
    nombre = " ".join(nombre.split())
    candidatos: dict[str, str] = {clave(c): c for c in catalogo(db)}
    if not solo_catalogo:
        for (curso,) in db.query(SesionAprendizaje.curso).distinct():
            candidatos.setdefault(clave(curso), curso)
    k = clave(nombre)
    if k in candidatos:
        return candidatos[k]
    # "Física I" y "Física II" son cursos distintos aunque se parezcan
    mismos_numeros = [c for c in candidatos if _numeros(c) == _numeros(k)]
    parecido = difflib.get_close_matches(k, mismos_numeros, n=1, cutoff=PARECIDO_MINIMO)
    return candidatos[parecido[0]] if parecido else nombre


_NUMERO = re.compile(r"^(?:\d+|i{1,3}|iv|v|vi{0,3}|ix|x)$")


def _numeros(k: str) -> list[str]:
    return [t for t in k.split() if _NUMERO.match(t)]


def mismo_curso(a: str, b: str) -> bool:
    return clave(a) == clave(b)
