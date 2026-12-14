"""
Sesión del revisor del consejo (D-24) y «Mis envíos» del profesor (GET /products/mine).

D-24: /auth/me y /auth/refresh exigían el rol de profesor. Un miembro del consejo (rol
«reviewer», que se asigna en la base y no viene del directorio) iniciaba sesión, pero /auth/me le
respondía 403 y el frontend lo trataba como visitante: no podía llegar a ninguna pantalla.

«Mis envíos» devuelve las obras del profesor con sesión en todos sus estados (pendiente,
verificada o rechazada con su motivo), de la más reciente a la más antigua.
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services.ldap_service import LDAPService

LOGIN_URL = "/api/v1/auth/login"
MINE_URL = "/api/v1/products/mine"


def _sesion(monkeypatch, username):
    identidad = {"username": username, "full_name": username.title(), "email": f"{username}@yachaytech.edu.ec",
                 "dn": f"uid={username}"}
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: identidad),
    )
    cliente = TestClient(app)
    assert cliente.post(LOGIN_URL, json={"username": username, "password": "clave"}).status_code == 200
    return cliente


def _revisor(db_session):
    db_session.add(User(username="rrevisora", email="rrevisora@yachaytech.edu.ec", full_name="Rosa Revisora",
                        role="reviewer"))
    db_session.commit()


def test_d24_el_revisor_mantiene_su_sesion(monkeypatch, db_session):
    _revisor(db_session)
    cliente = _sesion(monkeypatch, "rrevisora")

    perfil = cliente.get("/api/v1/auth/me")
    assert perfil.status_code == 200
    assert perfil.json()["role"] == "reviewer"
    assert cliente.post("/api/v1/auth/refresh").status_code == 200
    assert cliente.get("/api/v1/products/review-queue").status_code == 200


def test_d24_un_rol_ajeno_al_sistema_sigue_sin_sesion():
    from app.core.security import create_access_token

    cliente = TestClient(app)
    cliente.cookies.set("access_token", create_access_token({"sub": "x", "role": "student"}))
    assert cliente.get("/api/v1/auth/me").status_code == 403
    assert TestClient(app).get("/api/v1/auth/me").status_code == 401


def _obra(owner_id, titulo, estado, dias, motivo=None):
    return Product(owner_id=owner_id, school="ECMC", type="publicacion", title=titulo, authors=["Ana Morales"],
                   year=2025, research_line="Ciencia de datos", status=estado, source="manual",
                   review_reason=motivo, created_at=datetime(2026, 12, 1) + timedelta(days=dias))


def test_mis_envios_trae_solo_las_obras_propias_en_todos_los_estados(monkeypatch, db_session):
    cliente = _sesion(monkeypatch, "amorales")
    ana = db_session.query(User).filter_by(username="amorales").one()
    otro = User(username="otro", email="otro@yachaytech.edu.ec", full_name="Otro Profesor", role="professor")
    db_session.add(otro)
    db_session.flush()
    db_session.add_all([
        _obra(ana.id, "Pendiente", "cargado", 3),
        _obra(ana.id, "Verificada", "verificado", 1),
        _obra(ana.id, "Rechazada", "rechazado", 2, motivo="Falta el DOI de la versión publicada."),
        _obra(otro.id, "De otro profesor", "cargado", 4),
    ])
    db_session.commit()

    obras = cliente.get(MINE_URL).json()
    assert [o["title"] for o in obras] == ["Pendiente", "Rechazada", "Verificada"]
    assert {o["title"]: o["status"] for o in obras} == {
        "Pendiente": "cargado", "Rechazada": "rechazado", "Verificada": "verificado"}
    assert obras[1]["review_reason"] == "Falta el DOI de la versión publicada."


def test_mis_envios_exige_sesion_de_profesor(monkeypatch, db_session):
    assert TestClient(app).get(MINE_URL).status_code == 401
    _revisor(db_session)
    assert _sesion(monkeypatch, "rrevisora").get(MINE_URL).status_code == 403
