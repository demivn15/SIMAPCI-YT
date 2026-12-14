"""
D-25 (seguridad): el grupo de profesores y el del decano se comparan por su nombre exacto.

Antes se buscaba el nombre del grupo como texto dentro del DN de memberOf. Con el grupo
«professors», también entraban «cn=exprofessors», «cn=professors-inactive» o un grupo que cuelga
de «ou=professors»; y con el grupo del decano «deans», un «cn=deans-assistants» entraba como decano.
Las pruebas corren el LDAPService real contra el directorio en memoria (tests/support).
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.user import User
from app.services.ldap_service import _is_group
from tests.support import directorio_ldap as d

LOGIN_URL = "/api/v1/auth/login"
BASE = "ou=groups,dc=yachaytech,dc=edu,dc=ec"


def _usuario(uid, grupos):
    return {"uid": uid, "password": "Clave-2026!", "cn": f"Usuario {uid}", "mail": f"{uid}@yachaytech.edu.ec",
            "groups": grupos}


def _login(uid):
    return TestClient(app).post(LOGIN_URL, json={"username": uid, "password": "Clave-2026!"})


@pytest.mark.parametrize(
    "grupo",
    [
        f"cn=exprofessors,{BASE}",
        f"cn=professors-inactive,{BASE}",
        "cn=students,ou=professors,dc=yachaytech,dc=edu,dc=ec",
        f"cn=old-professors-2019,{BASE}",
    ],
)
def test_un_grupo_que_solo_contiene_el_nombre_no_da_acceso(monkeypatch, db_session, grupo):
    d.instalar_directorio(monkeypatch, (_usuario("intruso", [grupo]),))
    assert _login("intruso").status_code == 401
    assert db_session.query(User).count() == 0


def test_el_grupo_exacto_si_da_acceso_sin_importar_mayusculas(monkeypatch, db_session):
    d.instalar_directorio(monkeypatch, (_usuario("profe", [f"CN=Professors,{BASE.upper()}"]),))
    assert _login("profe").status_code == 200


def test_un_grupo_parecido_al_del_decano_no_da_el_rol_de_decano(monkeypatch, db_session):
    monkeypatch.setattr(settings, "LDAP_DEAN_GROUP_CN", "deans")
    d.instalar_directorio(monkeypatch, (
        _usuario("asistente", [d.GRUPO_PROFESORES, f"cn=deans-assistants,{BASE}"]),
        _usuario("decana", [d.GRUPO_PROFESORES, f"cn=deans,{BASE}"]),
    ))
    assert _login("asistente").status_code == 200
    assert _login("decana").status_code == 200
    roles = {u.username: u.role for u in db_session.query(User).all()}
    assert roles == {"asistente": "professor", "decana": "dean"}


@pytest.mark.parametrize(
    ("dn", "esperado"),
    [
        (f"cn=professors,{BASE}", True),
        (f"cn=exprofessors,{BASE}", False),
        (f"ou=professors,{BASE}", False),
        ("esto no es un DN", False),
        ("", False),
    ],
)
def test_is_group_compara_el_primer_componente(dn, esperado):
    assert _is_group(dn, "professors") is esperado
