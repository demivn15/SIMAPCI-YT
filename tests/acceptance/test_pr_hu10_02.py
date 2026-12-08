"""
PR-HU10-02 (PGPCECMC-118) - Actualización del total del periodo al registrar una publicación.
Criterio: CA29.
Responsable: Camilo Vásquez (tester). Parte de T-HU10-06 (PGPCECMC-82).

Procedimiento (Jira): registrar una nueva publicación y recargar el dashboard.
Resultado esperado (Jira): el total del periodo aumenta en una unidad.

Una publicación registrada a mano queda «cargada» hasta que el Comité la verifica (HU12), y el
dashboard solo cuenta lo verificado (D-HU09-01). Por eso el flujo completo es: el profesor la
registra por la API, el consejero la aprueba por la API y se vuelve a pedir la serie
(GET /api/v1/metrics/timeline), como lo hace el dashboard al recargarse. El periodo es el año
(D-HU10-01).

Servicios simulados: directorio LDAP (sesión real del profesor y del consejero).
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from tests.support.directorio_ldap import PROFESOR, instalar_directorio

LOGIN_URL = "/api/v1/auth/login"
PRODUCTS_URL = "/api/v1/products"
TIMELINE_URL = "/api/v1/metrics/timeline"
OVERVIEW_URL = "/api/v1/metrics/overview"

# Producción ya verificada antes de la prueba: 2023 -> 2 obras, 2024 -> 3 y 2025 -> 1
EXISTENTES = {2023: 2, 2024: 3, 2025: 1}


def _publicacion(titulo, year):
    return {"type": "publicacion", "title": titulo, "authors": ["María García"], "year": year,
            "research_line": "Ciencia de datos"}


@pytest.fixture
def escuela(db_session):
    autora = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(autora)
    db_session.flush()
    for year, cantidad in EXISTENTES.items():
        for numero in range(cantidad):
            db_session.add(Product(owner_id=autora.id, school="ECMC", type="publicacion", title=f"Obra {year}-{numero}",
                                   authors=["Ana Morales"], year=year, research_line="Ciencia de datos",
                                   status="verificado", source="orcid"))
    db_session.commit()


@pytest.fixture
def profesor(monkeypatch):
    instalar_directorio(monkeypatch)
    cliente = TestClient(app)
    respuesta = cliente.post(LOGIN_URL, json={"username": PROFESOR["uid"], "password": PROFESOR["password"]})
    assert respuesta.status_code == 200
    return cliente


@pytest.fixture
def consejero(monkeypatch, db_session):
    """Miembro del Comité (rol 'reviewer') con sesión iniciada."""
    usuario = User(username="consejo1", email="consejo1@yachaytech.edu.ec", full_name="Consejo ECMC", role="reviewer")
    db_session.add(usuario)
    db_session.commit()
    monkeypatch.setattr(
        "app.services.ldap_service.LDAPService.authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: {
            "username": usuario.username, "full_name": usuario.full_name, "email": usuario.email,
        }),
    )
    cliente = TestClient(app)
    assert cliente.post(LOGIN_URL, json={"username": usuario.username, "password": "x"}).status_code == 200
    return cliente


def _serie() -> dict[int, int]:
    """Lo que muestra el dashboard al recargarse: total por año."""
    respuesta = TestClient(app).get(TIMELINE_URL)
    assert respuesta.status_code == 200
    return {punto["year"]: punto["total"] for punto in respuesta.json()["items"]}


def _total() -> int:
    return TestClient(app).get(OVERVIEW_URL).json()["total_products"]


def _registrar(profesor, titulo, year) -> str:
    respuesta = profesor.post(PRODUCTS_URL, json=_publicacion(titulo, year))
    assert respuesta.status_code == 201
    return respuesta.json()["id"]


def test_cp01_el_total_del_periodo_aumenta_exactamente_en_uno(escuela, profesor, consejero):
    """CP-01 · CA29: se registra y aprueba una publicación de 2024; ese año pasa de 3 a 4 y los
    demás años no cambian."""
    antes, total_antes = _serie(), _total()
    assert antes == EXISTENTES

    product_id = _registrar(profesor, "Redes neuronales para cultivos andinos", 2024)
    assert consejero.patch(f"{PRODUCTS_URL}/{product_id}/review", json={"decision": "verificado"}).status_code == 200

    assert _serie() == {**EXISTENTES, 2024: 4}
    assert _total() == total_antes + 1


def test_cp02_mientras_no_se_verifica_el_total_no_cambia(escuela, profesor, consejero, db_session):
    """CP-02 · CA29: una publicación «cargada» o rechazada no entra en la serie."""
    pendiente = _registrar(profesor, "Obra en revisión", 2024)
    rechazada = _registrar(profesor, "Obra rechazada", 2024)
    assert _serie() == EXISTENTES

    decision = {"decision": "rechazado", "reason": "La revista no está indexada."}
    assert consejero.patch(f"{PRODUCTS_URL}/{rechazada}/review", json=decision).status_code == 200

    assert _serie() == EXISTENTES
    assert _total() == sum(EXISTENTES.values())
    assert db_session.get(Product, pendiente).status == "cargado"  # sigue en revisión, fuera del dashboard


def test_cp03_un_periodo_nuevo_aparece_con_una_publicacion(escuela, profesor, consejero):
    """CP-03 · CA29: la primera publicación de 2026 crea ese periodo con total 1."""
    product_id = _registrar(profesor, "Primera obra de 2026", 2026)
    assert consejero.patch(f"{PRODUCTS_URL}/{product_id}/review", json={"decision": "verificado"}).status_code == 200

    assert _serie() == {**EXISTENTES, 2026: 1}


def test_cp04_aprobar_dos_veces_no_suma_dos_veces(escuela, profesor, consejero, db_session):
    """CP-04 · CA29 («exactamente en una unidad»): una segunda decisión sobre la misma obra se
    rechaza y el total no vuelve a subir."""
    product_id = _registrar(profesor, "Obra aprobada una sola vez", 2025)
    assert consejero.patch(f"{PRODUCTS_URL}/{product_id}/review", json={"decision": "verificado"}).status_code == 200

    repetida = consejero.patch(f"{PRODUCTS_URL}/{product_id}/review", json={"decision": "verificado"})

    assert repetida.status_code == 400
    assert _serie() == {**EXISTENTES, 2025: 2}
    assert db_session.get(Product, product_id).status == "verificado"
