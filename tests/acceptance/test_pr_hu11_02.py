"""
PR-HU11-02 (PGPCECMC-120) - Descarga sin resultados y error de generación.
Criterio: CA33.
Responsable: Camilo Vásquez (tester). Parte de T-HU11-08 (PGPCECMC-90).

Procedimiento (Jira): solicitar la descarga con un filtro sin resultados y forzar un error de
generación.
Resultado esperado (Jira): el sistema informa la situación y no entrega archivos vacíos o
corruptos sin aviso.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services import export_service

client = TestClient(app, raise_server_exceptions=False)
EXPORT = "/api/v1/products/catalog/export"


@pytest.fixture
def catalogo(db_session):
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(owner)
    db_session.flush()
    db_session.add(Product(owner_id=owner.id, school="ECMC", type="publicacion", title="Única obra",
                           authors=["Ana Morales"], year=2024, research_line="Ciencia de datos",
                           status="verificado", source="manual"))
    db_session.commit()


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_cp01_sin_resultados_se_informa_y_no_hay_archivo(catalogo, fmt):
    """CP-01 · CA33: un filtro sin coincidencias responde 404 con mensaje, no un archivo vacío."""
    response = client.get(EXPORT, params={"format": fmt, "q": "no existe ninguna obra así"})
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert "no se generó ningún archivo" in response.json()["detail"]
    assert "content-disposition" not in response.headers


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_cp02_error_de_generacion_se_informa_sin_archivo(catalogo, fmt, monkeypatch):
    """CP-02 · CA33: si la generación falla, se informa el error y no se entrega nada a medias."""
    def falla(*_args, **_kwargs):
        raise RuntimeError("disco lleno")

    monkeypatch.setitem(export_service.GENERATORS, fmt, falla)
    response = client.get(EXPORT, params={"format": fmt})
    assert response.status_code == 500
    assert response.json()["detail"] == "No se pudo generar el archivo. Inténtelo de nuevo en unos minutos."
    assert "disco lleno" not in response.text
    assert "content-disposition" not in response.headers


def test_cp03_un_archivo_vacio_tambien_es_un_error(catalogo, monkeypatch):
    """CP-03 · CA33: un generador que devuelve 0 bytes no se entrega como si fuera válido."""
    monkeypatch.setitem(export_service.GENERATORS, "csv", lambda *_a: b"")
    response = client.get(EXPORT, params={"format": "csv"})
    assert response.status_code == 500 and "content-disposition" not in response.headers


def test_cp04_volumen_excesivo_pide_filtrar(catalogo, monkeypatch):
    """CP-04 · T-HU11-06: si la vista supera el máximo por descarga, se pide agregar filtros (413)."""
    monkeypatch.setattr(export_service, "MAX_EXPORT_ROWS", 0)
    response = client.get(EXPORT, params={"format": "xlsx"})
    assert response.status_code == 413
    assert "Agregue filtros" in response.json()["detail"]


def test_cp05_formato_no_soportado(catalogo):
    """CP-05 · CA31: solo CSV, Excel (xlsx) y PDF."""
    assert client.get(EXPORT, params={"format": "docx"}).status_code == 422
    assert client.get(EXPORT).status_code == 422
