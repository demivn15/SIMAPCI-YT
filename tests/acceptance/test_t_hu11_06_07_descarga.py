"""
T-HU11-06 (PGPCECMC-88, volumen) y T-HU11-07 (PGPCECMC-89, errores e integración).

Prueban la RUTA de descarga `GET /api/v1/products/catalog/export` según el contrato del equipo
(docs/hu11-contrato-exportacion.md): es pública, descarga toda la producción verificada que
coincide con los filtros (no solo la página visible, CA16) y responde según el formato y el
volumen. La consulta y las filas ya las prueba T-HU11-02 (test_catalog_export_query.py); aquí se
prueba qué devuelve el endpoint:

  * 200 con el CSV (BOM, cabecera y una fila por obra), con el nombre del contrato.
  * 204 cuando ningún producto coincide con los filtros (sin cuerpo), para distinguirlo de 404.
  * 413 cuando se supera el tope de filas (CatalogExportTooLarge), en vez de recortar (T-HU11-06).
  * 422 cuando el formato (u otro parámetro) no es válido.
  * 501 mientras Excel y PDF no estén implementados (generación en 85-87).

Base de datos: la SQLite en memoria de conftest (db_session).
"""

import csv
import io
import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from app.services.catalog_service import CatalogExportTooLarge

EXPORT_URL = "/api/v1/products/catalog/export"
REVIEW_REASON = "Motivo interno del Comité que no debe salir del sistema."


@pytest.fixture
def publico():
    return TestClient(app)


def _producto(owner, **campos):
    datos = {
        "owner_id": owner.id,
        "school": "ECMC",
        "type": "publicacion",
        "authors": ["Autor Unico"],
        "research_line": "Ciencia de datos",
        "status": "verificado",
        "source": "manual",
    }
    datos.update(campos)
    return Product(**datos)


@pytest.fixture
def catalogo(db_session):
    """Cuatro obras verificadas (con citas conocidas, desconocidas y un 0 real) y dos fuera del
    catálogo (una cargada y una rechazada), para comprobar qué entra en la descarga."""
    ana = User(username="ana_dl", email="ana_dl@yachaytech.edu.ec", full_name="Ana Morales", role="professor")
    beto = User(username="beto_dl", email="beto_dl@yachaytech.edu.ec", full_name="Beto Salazar", role="professor")
    revisor = User(username="rev_dl", email="rev_dl@yachaytech.edu.ec", full_name="Rita Revisora", role="reviewer")
    db_session.add_all([ana, beto, revisor])
    db_session.flush()

    productos = {
        "articulo": _producto(
            ana,
            title="Metodos numericos en mallas",
            authors=["Ana Morales", "Lucia Perez"],
            year=2025,
            doi="10.5555/dl.2025.1",
            venue="Revista de Matematica Aplicada",
            reviewed_by=revisor.id,
            review_reason=REVIEW_REASON,
        ),
        "reciente": _producto(ana, title="Datos climaticos", year=2024, doi="10.5555/dl.2024.1"),
        "proyecto": _producto(
            beto,
            type="proyecto",
            title="Redes de sensores",
            year=2023,
            project_code="PRY-2023-01",
            project_status="activo",
            principal_investigator="Beto Salazar",
            end_year=2026,
        ),
        "antigua": _producto(beto, title="Ecuaciones diferenciales", year=2015),
        "pendiente": _producto(ana, title="Obra pendiente de revision", year=2025, status="cargado"),
        "rechazada": _producto(ana, title="Obra rechazada", year=2025, status="rechazado", review_reason=REVIEW_REASON),
    }
    db_session.add_all(productos.values())
    db_session.flush()

    db_session.add_all(
        [
            ProductBibliometrics(product_id=productos["articulo"].id, citations=12),   # conocidas
            ProductBibliometrics(product_id=productos["reciente"].id, citations=None),  # desconocidas (NULL)
            ProductBibliometrics(product_id=productos["antigua"].id, citations=0),      # un 0 real
        ]
    )
    db_session.commit()
    return {"ana": ana, "beto": beto, "revisor": revisor, **productos}


def _filas(respuesta):
    """Las filas del CSV como dicts por encabezado, quitando el BOM inicial."""
    texto = respuesta.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto)))


def test_cp01_descarga_todo_lo_verificado_con_el_nombre_del_contrato(publico, catalogo):
    """CP-01 · CA16 · La descarga trae toda la producción verificada filtrada (no una página),
    como CSV con BOM, cabecera y el nombre simapci-produccion-AAAAMMDD.csv."""
    respuesta = publico.get(EXPORT_URL, params={"format": "csv"})

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/csv")
    assert respuesta.content.startswith(b"\xef\xbb\xbf")  # BOM UTF-8 para Excel
    assert re.search(r'filename="simapci-produccion-\d{8}\.csv"', respuesta.headers["content-disposition"])

    filas = _filas(respuesta)
    titulos = {fila["Título"] for fila in filas}
    assert titulos == {"Metodos numericos en mallas", "Datos climaticos", "Redes de sensores", "Ecuaciones diferenciales"}
    # Lo que no está verificado no se descarga.
    assert "Obra pendiente de revision" not in titulos
    assert "Obra rechazada" not in titulos


def test_cp02_un_filtro_reduce_la_descarga(publico, catalogo):
    """CP-02 · La descarga aplica los mismos filtros de HU06: solo los proyectos."""
    respuesta = publico.get(EXPORT_URL, params={"format": "csv", "type": "proyecto"})

    assert respuesta.status_code == 200
    filas = _filas(respuesta)
    assert [fila["Título"] for fila in filas] == ["Redes de sensores"]
    assert filas[0]["Tipo"] == "Proyecto"  # el tipo se muestra legible


def test_cp03_sin_coincidencias_devuelve_204_sin_cuerpo(publico, catalogo):
    """CP-03 · Ningún producto coincide con los filtros: 204 sin cuerpo (no 404), para que la
    pantalla lo distinga de «la ruta no existe»."""
    respuesta = publico.get(EXPORT_URL, params={"format": "csv", "year_from": 1800, "year_to": 1801})

    assert respuesta.status_code == 204
    assert respuesta.content == b""


@pytest.mark.parametrize("params", [{}, {"format": "docx"}], ids=["sin formato", "formato inválido"])
def test_cp04_formato_invalido_o_ausente_da_422(publico, catalogo, params):
    """CP-04 · `format` es obligatorio y solo admite csv|xlsx|pdf; cualquier otra cosa da 422."""
    assert publico.get(EXPORT_URL, params=params).status_code == 422


@pytest.mark.parametrize("formato", ["xlsx", "pdf"])
def test_cp05_excel_y_pdf_todavia_no_disponibles_dan_501(publico, catalogo, formato):
    """CP-05 · Mientras la generación de Excel y PDF (85-87) no esté, esos formatos dan 501."""
    respuesta = publico.get(EXPORT_URL, params={"format": formato})

    assert respuesta.status_code == 501


def test_cp06_superar_el_tope_de_volumen_da_413(publico, catalogo, monkeypatch):
    """CP-06 · T-HU11-06 · Si la consulta supera el tope de filas, el endpoint responde 413 en
    lugar de generar un archivo recortado."""
    def _demasiadas(*_args, **_kwargs):
        raise CatalogExportTooLarge(10_000)

    monkeypatch.setattr("app.api.v1.products.catalog_export_rows", _demasiadas)
    respuesta = publico.get(EXPORT_URL, params={"format": "csv"})

    assert respuesta.status_code == 413
    assert "10000" in respuesta.json()["detail"] or "10 000" in respuesta.json()["detail"]


def test_cp07_las_citas_desconocidas_salen_vacias_y_el_cero_se_conserva(publico, catalogo):
    """CP-07 · Las citas desconocidas (NULL) salen vacías, nunca como 0 (D-HU09-01); un 0 real sí
    se escribe como 0."""
    filas = {fila["Título"]: fila for fila in _filas(publico.get(EXPORT_URL, params={"format": "csv"}))}

    assert filas["Metodos numericos en mallas"]["Citas"] == "12"
    assert filas["Datos climaticos"]["Citas"] == ""   # desconocidas
    assert filas["Ecuaciones diferenciales"]["Citas"] == "0"  # un 0 real


def test_cp08_el_csv_no_lleva_datos_privados(publico, catalogo):
    """CP-08 · La descarga es la cara pública de la obra: no lleva el motivo de revisión ni el id
    del revisor, igual que CatalogProductResponse."""
    texto = publico.get(EXPORT_URL, params={"format": "csv"}).content.decode("utf-8-sig")

    assert REVIEW_REASON not in texto
    assert catalogo["revisor"].id not in texto
