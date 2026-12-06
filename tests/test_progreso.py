"""Progreso guardado por cuenta: retomar la materia, listar materias e historial."""

from tests.test_chat import ChatProvider, _chat


def _sesion(client, course, email="luis@urp.edu.pe"):
    resp = client.post(
        "/api/v1/sessions",
        json={"student_name": "Luis", "student_email": email, "course": course},
    )
    assert resp.status_code == 201
    return resp.json()


def test_misma_materia_retoma_la_sesion_y_su_historial(make_client) -> None:
    with make_client(ChatProvider(practice_topic="Causas de la independencia")) as client:
        primera = _sesion(client, "Historia del Perú")
        _chat(client, primera["session_id"], message="Ponme un ejercicio")

        # Otro día, escribe la materia sin mayúsculas ni tildes
        otra_vez = _sesion(client, "historia  del peru")
        assert otra_vez["session_id"] == primera["session_id"]
        assert otra_vez["resumed"] is True
        assert otra_vez["student_name"] == "Luis"

        historia = client.get(f"/api/v1/sessions/{primera['session_id']}/history").json()
    assert [m["role"] for m in historia["messages"]] == ["estudiante", "asistente"]
    assert historia["messages"][0]["content"] == "Ponme un ejercicio"
    assert len(historia["exercises"]) == 1
    assert "model_solution" not in historia["exercises"][0]


def test_lista_las_materias_del_estudiante(make_client) -> None:
    with make_client(ChatProvider()) as client:
        historia = _sesion(client, "Historia")
        quimica = _sesion(client, "Química")
        _sesion(client, "Física", email="otra@urp.edu.pe")
        cursos = client.get(f"/api/v1/students/{historia['student_id']}/courses").json()
    assert {c["course"] for c in cursos} == {"Historia", "Química"}
    assert quimica["resumed"] is False
    assert all(c["exercises"] == 0 and c["solved"] == 0 for c in cursos)


def test_historial_y_materias_inexistentes_dan_404(make_client) -> None:
    falso = "00000000-0000-0000-0000-000000000009"
    with make_client(ChatProvider()) as client:
        assert client.get(f"/api/v1/sessions/{falso}/history").status_code == 404
        assert client.get(f"/api/v1/students/{falso}/courses").status_code == 404


def test_fisica_i_y_fisica_ii_son_cursos_distintos(make_client) -> None:
    with make_client(ChatProvider()) as client:
        _sesion(client, "Física I")
        assert _sesion(client, "Fisica II", email="otra@urp.edu.pe")["course"] == "Fisica II"
        assert _sesion(client, "fisica i", email="otro@urp.edu.pe")["course"] == "Física I"


def test_mi_avance_resume_lo_que_hizo_el_estudiante(make_client) -> None:
    with make_client(ChatProvider(practice_topic="Causas de la independencia")) as client:
        s = _sesion(client, "Historia del Perú")
        _chat(client, s["session_id"], message="Ponme un ejercicio")
        avance = client.get(f"/api/v1/sessions/{s['session_id']}/progress").json()
        falso = "00000000-0000-0000-0000-000000000009"
        assert client.get(f"/api/v1/sessions/{falso}/progress").status_code == 404
    assert avance["course"] == "Historia del Perú"
    assert avance["exercises"] == 1 and avance["questions"] == 1
    assert avance["topics"][0]["topic"] == "Causas de la independencia"
    assert avance["streak_days"] == 1
    assert len(avance["week"]) == 7 and avance["week"][-1]["active"] is True
    assert avance["average_score"] is None and avance["scores"] == []
