"""
PR-HU11-02 (PGPCECMC-120) - Descarga sin resultados y error de generación.
Criterio: CA33.
Responsable: Camilo Vásquez (tester). Parte de T-HU11-08 (PGPCECMC-90).

Procedimiento (Jira): solicitar la descarga con un filtro sin resultados y forzar un error de
generación.
Resultado esperado (Jira): el sistema informa la situación y no entrega archivos vacíos o
corruptos sin aviso.

Respuestas según el contrato (docs/hu11-contrato-exportacion.md, sección 2): 204 sin resultados (la
pantalla muestra su propio mensaje), 413 si se supera el tope de filas y 500 sin trazas ni mensajes
internos si la generación falla. La pantalla de estos casos la prueban CatalogDownload.test.jsx y
PublicCatalogPage.hu11-descarga.test.jsx.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import products as products_api
from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services.catalog_service import CatalogExportTooLarge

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


def _sin_archivo(response):
    assert "content-disposition" not in response.headers


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_cp01_sin_resultados_se_informa_y_no_hay_archivo(catalogo, fmt):
    """CP-01 · CA33: un filtro sin coincidencias responde 204 sin cuerpo, no un archivo vacío."""
    response = client.get(EXPORT, params={"format": fmt, "q": "no existe ninguna obra así"})
    assert response.status_code == 204
    assert response.content == b""
    _sin_archivo(response)


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_cp02_error_de_generacion_se_informa_sin_archivo(catalogo, fmt, monkeypatch):
    """CP-02 · CA33: si la generación falla, se responde 500 sin trazas ni mensajes internos y sin
    archivo a medias (la pantalla muestra su propio mensaje)."""
    def falla(*_args, **_kwargs):
        raise RuntimeError("disco lleno en /var/tmp")

    monkeypatch.setattr(products_api, "render_export", falla)
    response = client.get(EXPORT, params={"format": fmt})
    assert response.status_code == 500
    assert "disco lleno" not in response.text and "Traceback" not in response.text
    _sin_archivo(response)


@pytest.mark.parametrize("vacio", ["", b""])
def test_cp03_un_archivo_vacio_no_se_entrega_como_valido(catalogo, vacio, monkeypatch):
    """CP-03 · CA33: si el generador devuelve un archivo vacío, se informa el error en vez de
    entregarlo como una descarga válida."""
    monkeypatch.setattr(products_api, "render_export", lambda *_a: (vacio, "text/csv; charset=utf-8", "csv"))
    response = client.get(EXPORT, params={"format": "csv"})
    assert response.status_code == 500
    assert response.content != vacio
    _sin_archivo(response)


def test_cp04_volumen_excesivo_pide_acotar_con_filtros(catalogo, monkeypatch):
    """CP-04 · CA33 con T-HU11-06: si la vista supera el máximo por descarga, se informa con 413 y
    se pide acotar con los filtros, en vez de entregar un archivo recortado."""
    def demasiadas(*_args, **_kwargs):
        raise CatalogExportTooLarge(10_000)

    monkeypatch.setattr(products_api, "catalog_export_rows", demasiadas)
    response = client.get(EXPORT, params={"format": "xlsx"})
    assert response.status_code == 413
    assert "Acote la búsqueda con los filtros" in response.json()["detail"]
    _sin_archivo(response)


def test_cp05_solo_csv_excel_y_pdf(catalogo):
    """CP-05 · CA33: un formato no soportado o ausente se rechaza (422) sin generar nada."""
    for params in ({"format": "docx"}, {}):
        response = client.get(EXPORT, params=params)
        assert response.status_code == 422
        _sin_archivo(response)
