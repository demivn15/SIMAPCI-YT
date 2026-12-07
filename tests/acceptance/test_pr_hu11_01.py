"""
PR-HU11-01 (PGPCECMC-119) - Descarga en tres formatos de una vista filtrada.
Criterios: CA31 y CA32.
Responsable: Camilo Vásquez (tester). Parte de T-HU11-08 (PGPCECMC-90).

Procedimiento (Jira): descargar en los tres formatos una misma vista filtrada y compararla con el
listado en pantalla.
Resultado esperado (Jira): los tres archivos abren correctamente y su contenido coincide con la
vista filtrada.

Cada archivo se abre con una librería independiente (csv, openpyxl, pdfplumber) y se compara con
lo que devuelve GET /products/catalog con los mismos filtros.
"""

import csv
import io
import re

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app
from app.models.product import Product
from app.models.user import User

client = TestClient(app)
EXPORT = "/api/v1/products/catalog/export"
VISTA = {"type": "publicacion", "year_from": 2022, "research_line": "Inteligencia artificial"}


@pytest.fixture
def catalogo(db_session):
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(owner)
    db_session.flush()
    datos = [
        ("Redes neuronales para cultivos andinos", 2024, "Inteligencia artificial", "publicacion", "articulo"),
        ("Visión por computador en la Amazonía — un estudio", 2023, "Inteligencia artificial", "publicacion", "capitulo_libro"),
        ("Aprendizaje profundo: ñandúes y cóndores", 2022, "Inteligencia artificial", "publicacion", "proceedings"),
        ("Fuera de la vista: año 2019", 2019, "Inteligencia artificial", "publicacion", "articulo"),
        ("Fuera de la vista: otra línea", 2024, "Ciencia de datos", "publicacion", "articulo"),
        ("Fuera de la vista: proyecto", 2024, "Inteligencia artificial", "proyecto", None),
    ]
    for i, (title, year, line, kind, work_type) in enumerate(datos):
        db_session.add(Product(
            owner_id=owner.id, school="ECMC", type=kind, title=title, authors=["Ana Morales", "Luis Paredes"],
            year=year, research_line=line, status="verificado", source="orcid", work_type=work_type,
            doi=f"10.1000/ia-{i}" if kind == "publicacion" else None,
            project_code="ECMC-IA-1" if kind == "proyecto" else None,
            project_status="activo" if kind == "proyecto" else None,
            venue="Revista de prueba" if kind == "publicacion" else None,
        ))
    db_session.commit()
    return [item["title"] for item in client.get("/api/v1/products/catalog", params={**VISTA, "limit": 100}).json()["items"]]


def _descargar(fmt):
    response = client.get(EXPORT, params={**VISTA, "format": fmt})
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers["content-disposition"]
    return response


def test_cp01_csv_coincide_con_la_vista(catalogo):
    """CP-01 · CA31 y CA32 (CSV): mismas obras, en el mismo orden, con tildes y eñes intactas."""
    response = _descargar("csv")
    assert response.headers["content-type"].startswith("text/csv")
    filas = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert [f["Título"] for f in filas] == catalogo
    assert len(catalogo) == 3
    assert {f["Tipo de obra"] for f in filas} == {"Artículo", "Capítulo de libro", "Proceedings (memorias de congreso)"}
    assert filas[0]["Autores"] == "Ana Morales; Luis Paredes"


def test_cp01b_nombre_del_archivo_segun_el_contrato(catalogo):
    """CP-01 · Contrato de HU11: «simapci-produccion-AAAAMMDD.<ext>» en filename y filename*."""
    for fmt in ("csv", "xlsx", "pdf"):
        disposicion = _descargar(fmt).headers["content-disposition"]
        assert re.fullmatch(
            rf'attachment; filename="simapci-produccion-\d{{8}}\.{fmt}"; filename\*=UTF-8\'\'simapci-produccion-\d{{8}}\.{fmt}',
            disposicion,
        ), disposicion


def test_cp02_excel_coincide_con_la_vista(catalogo):
    """CP-02 · CA31 y CA32 (Excel): el libro abre y su hoja «Producción» trae las mismas obras."""
    response = _descargar("xlsx")
    libro = load_workbook(io.BytesIO(response.content))
    hoja = libro["Producción"]
    filas = list(hoja.iter_rows(values_only=True))
    assert filas[0][0] == "Título"
    assert [fila[0] for fila in filas[1:]] == catalogo
    filtros = [fila[0] for fila in libro["Filtros"].iter_rows(values_only=True) if fila[0]]
    assert "Tipo: Obra de relevancia" in filtros and "Línea: Inteligencia artificial" in filtros


def test_cp03_pdf_coincide_con_la_vista(catalogo):
    """CP-03 · CA31 y CA32 (PDF): el historial abre, lista cada obra de la vista y ninguna otra."""
    response = _descargar("pdf")
    assert response.content.startswith(b"%PDF")
    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        texto = "\n".join(page.extract_text() or "" for page in pdf.pages)
    for titulo in catalogo:
        assert titulo.split(":")[0].split("—")[0].strip() in texto
    assert "Fuera de la vista" not in texto
    assert "3 productos" in texto and "Periodo: 2022–hoy" in texto


def test_cp04_historial_de_un_profesor(catalogo, db_session):
    """CP-04 · CA31: con el filtro de profesor, el PDF se titula como su historial."""
    ana = db_session.query(User).filter_by(username="ana").one()
    response = client.get(EXPORT, params={"owner_id": ana.id, "format": "pdf"})
    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        assert "Historial de producción de Ana Morales" in pdf.pages[0].extract_text()
