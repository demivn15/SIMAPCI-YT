"""
Perfil de decano (pedido del cliente): se reconoce por el grupo LDAP_DEAN_GROUP_CN, entra con rol
«dean», conserva lo del profesor (sesión, registro de obras) y es el único con «Comparar docentes»
(eso lo controla el frontend; aquí se prueba el rol que lo habilita).
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.user import User
from app.services import ldap_service
from app.services.ldap_service import LDAPService
from app.services.user_service import LdapIdentity, UserService

PROFESSOR_GROUP = settings.LDAP_PROFESSOR_GROUP_CN
DEAN_GROUP = "decanato_ecmc"


# --- Directorio --------------------------------------------------------------------------

class _ServiceConnection:
    """Conexión de servicio simulada: encuentra al usuario con los grupos indicados."""

    def __init__(self, groups):
        self.groups = groups
        self.entries = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def search(self, search_filter="", **_kwargs):
        if "objectClass=group" in search_filter:
            # Búsqueda del grupo (método B): encuentra el grupo solo si el usuario es miembro.
            self.entries = [object()] if any(f"(cn={g})" in search_filter for g in self.groups) else []
        else:
            self.entries = [SimpleNamespace(
                entry_dn="uid=dean,ou=people,dc=planetexpress,dc=com",
                uid="dean", cn="Decana Ruiz", mail="dean@planetexpress.com",
                memberOf=[f"cn={g},ou=people,dc=planetexpress,dc=com" for g in self.groups],
            )]
        return True


class _UserConnection:
    def __init__(self, *_args, **_kwargs):
        pass

    def bind(self):
        return True


def _directory(monkeypatch, groups, dean_group=DEAN_GROUP):
    monkeypatch.setattr(settings, "LDAP_DEAN_GROUP_CN", dean_group)
    monkeypatch.setattr(LDAPService, "_get_service_connection", staticmethod(lambda: _ServiceConnection(groups)))
    monkeypatch.setattr(ldap_service, "Connection", _UserConnection)
    monkeypatch.setattr(ldap_service, "Server", lambda *a, **k: None)


def test_miembro_del_grupo_del_decano_entra_como_decano(monkeypatch):
    _directory(monkeypatch, [DEAN_GROUP])
    user = LDAPService.authenticate_and_authorize_professor("dean", "clave")
    assert user["is_dean"] is True


def test_profesor_sin_grupo_de_decano_no_es_decano(monkeypatch):
    _directory(monkeypatch, [PROFESSOR_GROUP])
    user = LDAPService.authenticate_and_authorize_professor("dean", "clave")
    assert user["is_dean"] is False


def test_sin_grupo_de_decano_configurado_nadie_es_decano(monkeypatch):
    _directory(monkeypatch, [PROFESSOR_GROUP, DEAN_GROUP], dean_group=None)
    user = LDAPService.authenticate_and_authorize_professor("dean", "clave")
    assert user["is_dean"] is False


def test_quien_no_es_profesor_ni_decano_no_entra(monkeypatch):
    _directory(monkeypatch, ["ship_crew"])
    assert LDAPService.authenticate_and_authorize_professor("dean", "clave") is None


# --- Rol en la cuenta --------------------------------------------------------------------

def _identity(is_dean):
    return LdapIdentity(username="dean", full_name="Decana Ruiz", email="dean@yachaytech.edu.ec", is_dean=is_dean)


def test_primer_acceso_del_decano_crea_la_cuenta_con_rol_dean(db_session):
    result = UserService.provision_from_ldap(db_session, _identity(True))
    assert result.created and result.user.role == "dean"


def test_el_rol_se_sincroniza_con_el_directorio(db_session):
    UserService.provision_from_ldap(db_session, _identity(False))
    assert UserService.provision_from_ldap(db_session, _identity(True)).user.role == "dean"
    # Si deja el grupo del decano, vuelve a ser profesor.
    assert UserService.provision_from_ldap(db_session, _identity(False)).user.role == "professor"


def test_el_revisor_conserva_su_rol(db_session):
    db_session.add(User(username="dean", email="dean@yachaytech.edu.ec", full_name="Decana Ruiz", role="reviewer"))
    db_session.commit()
    assert UserService.provision_from_ldap(db_session, _identity(True)).user.role == "reviewer"


# --- Sesión y permisos -------------------------------------------------------------------

@pytest.fixture
def decano(monkeypatch):
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: {
            "username": username, "full_name": "Decana Ruiz", "email": "dean@planetexpress.com", "is_dean": True,
        }),
    )
    client = TestClient(app)
    assert client.post("/api/v1/auth/login", json={"username": "dean", "password": "x"}).status_code == 200
    return client


def test_el_decano_tiene_sesion_con_rol_dean(decano):
    me = decano.get("/api/v1/auth/me")
    assert me.status_code == 200 and me.json()["role"] == "dean"
    assert decano.post("/api/v1/auth/refresh").status_code == 200


def test_el_decano_puede_hacer_lo_del_profesor(decano):
    response = decano.post("/api/v1/products", json={
        "type": "publicacion", "title": "Gestión de la investigación en la ECMC", "authors": ["Decana Ruiz"],
        "year": 2026, "research_line": "Ciencia, Tecnología y Sociedad",
    })
    assert response.status_code == 201
    assert decano.get("/api/v1/notifications").status_code == 200


def test_las_obras_del_decano_suman_en_las_metricas(decano, db_session):
    from app.models.product import Product

    product_id = decano.post("/api/v1/products", json={
        "type": "publicacion", "title": "Indicadores de la ECMC", "authors": ["Decana Ruiz"],
        "year": 2025, "research_line": "Ciencia de datos",
    }).json()["id"]
    db_session.get(Product, product_id).status = "verificado"
    db_session.commit()

    items = decano.get("/api/v1/metrics/professors").json()["items"]
    dean_id = db_session.query(User).filter_by(username="dean").one().id

    assert [(i["full_name"], i["products"]) for i in items] == [("Decana Ruiz", 1)]
    assert decano.get(f"/api/v1/metrics/professors/{dean_id}").status_code == 200
