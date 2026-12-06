"""El panel docente solo se abre con el código de docente."""

from src.api.teacher_auth import require_teacher
from src.main import app
from tests.test_chat import ChatProvider

CODIGO = "DOCENTE-URP"


def _login(client, code=CODIGO, email="profe@urp.edu.pe"):
    return client.post(
        "/api/v1/teachers/login",
        json={"name": "Gipsy", "email": email, "access_code": code},
    )


def test_sin_token_o_con_token_falso_no_se_ve_el_panel(make_client) -> None:
    with make_client(ChatProvider()) as client:
        app.dependency_overrides.pop(require_teacher, None)
        assert client.get("/api/v1/audit").status_code == 401
        falso = {"Authorization": "Bearer 00000000-0000-0000-0000-000000000001.abc"}
        assert client.get("/api/v1/audit", headers=falso).status_code == 401


def test_codigo_incorrecto_no_entra(make_client) -> None:
    with make_client(ChatProvider()) as client:
        assert _login(client, code="adivinando").status_code == 401


def test_docente_entra_y_ve_el_panel(make_client) -> None:
    with make_client(ChatProvider()) as client:
        app.dependency_overrides.pop(require_teacher, None)
        r = _login(client)
        assert r.status_code == 200
        token = r.json()["token"]
        panel = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
        assert panel.status_code == 200
        # Entrar otra vez con el mismo correo es la misma cuenta
        assert _login(client).json()["teacher_id"] == r.json()["teacher_id"]


def test_correo_de_docente_no_entra_como_estudiante_ni_al_reves(make_client) -> None:
    with make_client(ChatProvider()) as client:
        _login(client)
        como_alumno = client.post(
            "/api/v1/sessions",
            json={"student_name": "Gipsy", "student_email": "profe@urp.edu.pe", "course": "Historia"},
        )
        assert como_alumno.status_code == 409
        client.post(
            "/api/v1/sessions",
            json={"student_name": "Ana", "student_email": "ana2@urp.edu.pe", "course": "Historia"},
        )
        assert _login(client, email="ana2@urp.edu.pe").status_code == 409
