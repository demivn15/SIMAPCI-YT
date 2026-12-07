"""
PR-HU10-01 (PGPCECMC-117) - Serie temporal con periodos sin publicaciones.
Criterios: CA28 y CA30.
Responsable: Camilo Vásquez (tester). Parte de T-HU10-06 (PGPCECMC-82).

Procedimiento (Jira): cargar publicaciones de varios periodos, incluido uno sin publicaciones, y
consultar el dashboard.
Resultado esperado (Jira): la serie muestra el total por periodo, con cero en el periodo vacío.

Periodo de agregación: el año (T-HU10-01). Datos: 2 obras en 2020, ninguna en 2021, 1 en 2022 y
3 en 2023; 1 pendiente en 2021 que no debe contar.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User

client = TestClient(app)
TIMELINE = "/api/v1/metrics/timeline"


@pytest.fixture
def produccion(db_session):
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(owner)
    db_session.flush()
    for year, status in ((2020, "verificado"), (2020, "verificado"), (2022, "verificado"), (2023, "verificado"),
                         (2023, "verificado"), (2023, "verificado"), (2021, "cargado")):
        db_session.add(Product(owner_id=owner.id, school="ECMC", type="publicacion", title=f"Obra {year}",
                               authors=["Ana Morales"], year=year, research_line="Ciencia de datos", status=status,
                               source="manual"))
    db_session.commit()


def _series(params=None):
    return [(p["year"], p["total"]) for p in client.get(TIMELINE, params=params).json()["items"]]


def test_cp01_total_por_ano_con_cero_en_el_ano_vacio(produccion):
    """CP-01 · CA28 y CA30: 2021 aparece con 0 (la obra pendiente no cuenta)."""
    assert _series() == [(2020, 2), (2021, 0), (2022, 1), (2023, 3)]


def test_cp02_el_periodo_filtrado_tambien_se_completa_con_ceros(produccion):
    """CP-02 · CA30: con el periodo 2019–2024, los años sin obras en los extremos también salen en 0."""
    assert _series({"year_from": 2019, "year_to": 2024}) == [
        (2019, 0), (2020, 2), (2021, 0), (2022, 1), (2023, 3), (2024, 0),
    ]


def test_cp03_sin_publicaciones_la_serie_esta_vacia_sin_errores(db_session):
    """CP-03 · CA30: sin obras verificadas la respuesta es una serie vacía, no un error."""
    response = client.get(TIMELINE)
    assert response.status_code == 200 and response.json()["items"] == []
