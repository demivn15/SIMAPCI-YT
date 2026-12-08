"""
T-HU11-04 (PGPCECMC-86, Excel/.xlsx) y T-HU11-05 (PGPCECMC-87, PDF).

Prueban que la ruta de descarga `GET /api/v1/products/catalog/export` genera también Excel y PDF,
no solo CSV: el mismo contenido verificado y filtrado que el listado (la consulta es de T-HU11-02),
pero en el formato pedido. Los códigos de la ruta (204 sin resultados, 413 por volumen, 422 por
formato inválido) ya son de T-HU11-06/07 y aquí solo se comprueba que valen igual para estos
formatos, además de que ya no responden 501.

Base de datos: la SQLite en memoria de conftest (db_session).
"""

import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from app.services.catalog_service import CatalogExportTooLarge

EXPORT_URL = "/api/v1/products/catalog/export"
REVIEW_REASON = "Motivo interno del Comité que no debe salir del sistema."
XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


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
    """Tres obras verificadas (con citas conocidas, desconocidas y un 0 real) y una rechazada."""
    ana = User(username="ana_fmt", email="ana_fmt@yachaytech.edu.ec", full_name="Ana Morales", role="professor")
    beto = User(username="beto_fmt", email="beto_fmt@yachaytech.edu.ec", full_name="Beto Salazar", role="professor")
    revisor = User(username="rev_fmt", email="rev_fmt@yachaytech.edu.ec", full_name="Rita Revisora", role="reviewer")
    db_session.add_all([ana, beto, revisor])
    db_session.flush()

    productos = {
        "articulo": _producto(
            ana,
            title="Metodos numericos en mallas",
            authors=["Ana Morales", "Lucia Perez"],
            year=2025,
            doi="10.5555/fmt.2025.1",
            venue="Revista de Matematica Aplicada",
            reviewed_by=revisor.id,
            review_reason=REVIEW_REASON,
        ),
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
        "rechazada": _producto(ana, title="Obra rechazada", year=2025, status="rechazado", review_reason=REVIEW_REASON),
    }
    db_session.add_all(productos.values())
    db_session.flush()
    db_session.add_all(
        [
            ProductBibliometrics(product_id=productos["articulo"].id, citations=12),
            ProductBibliometrics(product_id=productos["antigua"].id, citations=0),
        ]
    )
    db_session.commit()
    return {"ana": ana, "beto": beto, "revisor": revisor, **productos}


def _hoja(respuesta):
    return load_workbook(io.BytesIO(respuesta.content)).active


def test_cp01_excel_es_un_libro_valido_con_la_cabecera_y_las_obras(publico, catalogo):
    """CP-01 · T-HU11-04 · El Excel se descarga como un .xlsx válido, con la cabecera legible, una
    fila por obra verificada y los años como número."""
    respuesta = publico.get(EXPORT_URL, params={"format": "xlsx"})

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith(XLSX_MEDIA)
    assert '.xlsx"' in respuesta.headers["content-disposition"]

    hoja = _hoja(respuesta)
    assert hoja.cell(row=1, column=1).value == "Tipo"       # cabecera legible
    assert hoja.cell(row=1, column=2).value == "Título"
    titulos = {hoja.cell(row=fila, column=2).value for fila in range(2, hoja.max_row + 1)}
    assert titulos == {"Metodos numericos en mallas", "Redes de sensores", "Ecuaciones diferenciales"}
    assert "Obra rechazada" not in titulos                   # lo no verificado no se exporta
    assert isinstance(hoja.cell(row=2, column=4).value, int)  # el año es un número, no texto


def test_cp02_excel_respeta_los_filtros(publico, catalogo):
    """CP-02 · T-HU11-04 · El Excel aplica los mismos filtros de HU06: solo los proyectos."""
    hoja = _hoja(publico.get(EXPORT_URL, params={"format": "xlsx", "type": "proyecto"}))

    titulos = [hoja.cell(row=fila, column=2).value for fila in range(2, hoja.max_row + 1)]
    assert titulos == ["Redes de sensores"]
    assert hoja.cell(row=2, column=1).value == "Proyecto"    # el tipo se muestra legible


def test_cp03_el_excel_no_lleva_datos_privados(publico, catalogo):
    """CP-03 · T-HU11-04 · El Excel es la cara pública: sin motivo de revisión ni id del revisor."""
    hoja = _hoja(publico.get(EXPORT_URL, params={"format": "xlsx"}))
    texto = " ".join(str(celda.value) for fila in hoja.iter_rows() for celda in fila)

    assert REVIEW_REASON not in texto
    assert catalogo["revisor"].id not in texto


def test_cp04_pdf_se_descarga_como_documento_pdf(publico, catalogo):
    """CP-04 · T-HU11-05 · El PDF se descarga con el tipo y el nombre correctos y cabecera %PDF."""
    respuesta = publico.get(EXPORT_URL, params={"format": "pdf"})

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("application/pdf")
    assert '.pdf"' in respuesta.headers["content-disposition"]
    assert respuesta.content.startswith(b"%PDF-")


@pytest.mark.parametrize("formato", ["xlsx", "pdf"])
def test_cp05_excel_y_pdf_ya_no_responden_501(publico, catalogo, formato):
    """CP-05 · Excel y PDF ya están implementados: la ruta responde 200, no 501."""
    respuesta = publico.get(EXPORT_URL, params={"format": formato})

    assert respuesta.status_code == 200
    assert respuesta.status_code != 501


@pytest.mark.parametrize("formato", ["xlsx", "pdf"])
def test_cp06_sin_resultados_devuelve_204_en_todos_los_formatos(publico, catalogo, formato):
    """CP-06 · Sin coincidencias, también Excel y PDF responden 204 sin cuerpo (no un archivo vacío)."""
    respuesta = publico.get(EXPORT_URL, params={"format": formato, "year_from": 1800, "year_to": 1801})

    assert respuesta.status_code == 204
    assert respuesta.content == b""


@pytest.mark.parametrize("formato", ["xlsx", "pdf"])
def test_cp07_el_tope_de_volumen_da_413_en_todos_los_formatos(publico, catalogo, formato, monkeypatch):
    """CP-07 · T-HU11-06 · El tope de filas corta antes de generar, así que vale para cualquier formato."""
    def _demasiadas(*_args, **_kwargs):
        raise CatalogExportTooLarge(10_000)

    monkeypatch.setattr("app.api.v1.products.catalog_export_rows", _demasiadas)

    assert publico.get(EXPORT_URL, params={"format": formato}).status_code == 413
