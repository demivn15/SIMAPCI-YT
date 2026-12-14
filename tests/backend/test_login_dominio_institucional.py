"""
Dominio institucional en el login - CA02, PR-HU01-01 CP-05 (PGPCECMC-99).

Con LDAP_ALLOWED_EMAIL_DOMAIN definido (producción: yachaytech.edu.ec), el login rechaza un
correo de otro dominio aunque el directorio lo entregue, en el primer acceso y en los
siguientes. Sin ese valor no se comprueba, para que siga funcionando el LDAP de prueba del
equipo (correos @planetexpress.com).
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.user import User
from app.services.ldap_service import LDAPService
from app.services.user_service import LdapIdentity, NonInstitutionalEmailError, UserService

LOGIN_URL = "/api/v1/auth/login"


def _directorio(monkeypatch, email, username="mgarcia"):
    identidad = {"username": username, "full_name": "María García", "email": email, "dn": f"uid={username}"}
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: identidad),
    )


def _login(username="mgarcia"):
    return TestClient(app).post(LOGIN_URL, json={"username": username, "password": "clave-valida"})


@pytest.fixture
def produccion(monkeypatch):
    monkeypatch.setattr(settings, "LDAP_ALLOWED_EMAIL_DOMAIN", "yachaytech.edu.ec")


def test_correo_externo_se_rechaza_con_un_codigo_propio(produccion, monkeypatch, db_session):
    _directorio(monkeypatch, "mgarcia@gmail.com")
    respuesta = _login()
    assert respuesta.status_code == 403
    assert respuesta.json()["detail"]["code"] == "non_institutional_email"
    assert "set-cookie" not in respuesta.headers
    assert db_session.query(User).count() == 0


def test_correo_institucional_se_acepta_sin_importar_mayusculas(produccion, monkeypatch, db_session):
    _directorio(monkeypatch, "MGarcia@YachayTech.edu.ec")
    respuesta = _login()
    assert respuesta.status_code == 200
    assert db_session.query(User).one().email == "mgarcia@yachaytech.edu.ec"


def test_un_subdominio_parecido_no_cuenta_como_institucional(produccion, monkeypatch, db_session):
    for correo in ("mgarcia@yachaytech.edu.ec.com", "mgarcia@falso-yachaytech.edu.ec"):
        _directorio(monkeypatch, correo)
        assert _login().status_code == 403
    assert db_session.query(User).count() == 0


def test_si_el_correo_cambia_a_externo_en_el_directorio_no_entra_ni_se_cambia(produccion, monkeypatch, db_session):
    _directorio(monkeypatch, "mgarcia@yachaytech.edu.ec")
    assert _login().status_code == 200
    _directorio(monkeypatch, "mgarcia@gmail.com")
    assert _login().status_code == 403
    db_session.expire_all()
    assert db_session.query(User).one().email == "mgarcia@yachaytech.edu.ec"


def test_sin_dominio_configurado_funciona_el_ldap_de_prueba(monkeypatch, db_session):
    monkeypatch.setattr(settings, "LDAP_ALLOWED_EMAIL_DOMAIN", None)
    _directorio(monkeypatch, "professor@planetexpress.com", username="professor")
    assert _login(username="professor").status_code == 200


def test_el_servicio_rechaza_sin_pasar_por_http(db_session):
    identidad = LdapIdentity(username="externo", full_name="Externo", email="externo@gmail.com")
    with pytest.raises(NonInstitutionalEmailError):
        UserService.provision_from_ldap(db_session, identidad, allowed_domain="yachaytech.edu.ec")
    assert db_session.query(User).count() == 0
