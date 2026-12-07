"""
PR-HU10-02 (PGPCECMC-118) - Actualización del total del periodo al registrar una publicación.
Criterio: CA29.
Responsable: Camilo Vásquez (tester). Parte de T-HU10-06 (PGPCECMC-82).

Procedimiento (Jira): registrar una nueva publicación y recargar el dashboard.
Resultado esperado (Jira): el total del periodo aumenta en una unidad.

La publicación se registra por la API (como el profesor) y entra al catálogo cuando el Revisor la
verifica; por eso el total cambia al verificarse. El dashboard se consulta antes, para que el
resultado quede en el caché de T-HU09-04: así se prueba también que el caché no muestra el total
viejo (consistencia de T-HU10-04).
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services.ldap_service import LDAPService

TIMELINE = "/api/v1/metrics/timeline"


@pytest.fixture
def profesor(monkeypatch, db_session):
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: {
            "username": username, "full_name": "Ana Morales", "email": "ana@planetexpress.com",
        }),
    )
    client = TestClient(app)
    assert client.post("/api/v1/auth/login", json={"username": "ana", "password": "x"}).status_code == 200
    owner = db_session.query(User).filter_by(username="ana").one()
    for title in ("Obra 1", "Obra 2"):
        db_session.add(Product(owner_id=owner.id, school="ECMC", type="publicacion", title=title,
                               authors=["Ana Morales"], year=2025, research_line="Ciencia de datos",
                               status="verificado", source="manual"))
    db_session.commit()
    return client


def _total(client, year):
    return {p["year"]: p["total"] for p in client.get(TIMELINE).json()["items"]}.get(year, 0)


def test_cp01_el_total_del_periodo_aumenta_exactamente_en_uno(profesor, db_session):
    """CP-01 · CA29: 2 -> 3 en 2025 al verificarse la nueva publicación; los demás años no cambian."""
    assert _total(profesor, 2025) == 2

    nueva = profesor.post("/api/v1/products", json={
        "type": "publicacion", "work_type": "articulo", "title": "Obra nueva de 2025", "authors": ["Ana Morales"],
        "year": 2025, "research_line": "Ciencia de datos",
    })
    assert nueva.status_code == 201
    assert _total(profesor, 2025) == 2  # cargada, todavía no está en el catálogo

    db_session.get(Product, nueva.json()["id"]).status = "verificado"
    db_session.commit()

    series = {p["year"]: p["total"] for p in profesor.get(TIMELINE).json()["items"]}
    assert series == {2025: 3}


def test_cp02_registrar_en_otro_ano_no_altera_el_periodo(profesor, db_session):
    """CP-02 · CA29: una obra de 2023 suma en 2023 y deja 2025 igual; 2024 aparece en 0 (CA30)."""
    nueva = profesor.post("/api/v1/products", json={
        "type": "publicacion", "title": "Obra de 2023", "authors": ["Ana Morales"], "year": 2023,
        "research_line": "Ciencia de datos",
    })
    db_session.get(Product, nueva.json()["id"]).status = "verificado"
    db_session.commit()

    series = {p["year"]: p["total"] for p in profesor.get(TIMELINE).json()["items"]}
    assert series == {2023: 1, 2024: 0, 2025: 2}
