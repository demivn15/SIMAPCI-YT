"""
PR-HU11-01 (PGPCECMC-119) - Descarga en tres formatos de una vista filtrada.
Criterios: CA31 y CA32.
Responsable: Camilo Vásquez (tester). Parte de T-HU11-08 (PGPCECMC-90).

Procedimiento (Jira): descargar en los tres formatos una misma vista filtrada y compararla con el
listado en pantalla.
Resultado esperado (Jira): los tres archivos abren correctamente y su contenido coincide con la
vista filtrada.

Contrato: docs/hu11-contrato-exportacion.md (columnas, cabeceras y nombre del archivo). Cada archivo
se abre con una librería independiente (csv, openpyxl y pdfplumber) y se compara con lo que devuelve
GET /products/catalog con los mismos filtros, que es lo que ve la pantalla.
"""

import csv
import io
import re
from datetime import datetime, timezone

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services import catalog_export

client = TestClient(app)
EXPORT = "/api/v1/products/catalog/export"
CATALOGO = "/api/v1/products/catalog"
VISTA = {"type": "publicacion", "year_from": 2022, "research_line": "Inteligencia artificial"}


@pytest.fixture
def vista(db_session):
    """Tres obras dentro de la vista y tres fuera (otro año, otra línea y un proyecto)."""
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(owner)
    db_session.flush()
    datos = [
        ("Redes neuronales para cultivos andinos", 2024, "Inteligencia artificial", "publicacion"),
        ("Visión por computador en la Amazonía", 2023, "Inteligencia artificial", "publicacion"),
        ("Aprendizaje profundo: ñandúes y cóndores", 2022, "Inteligencia artificial", "publicacion"),
        ("Fuera de la vista por el año", 2019, "Inteligencia artificial", "publicacion"),
        ("Fuera de la vista por la línea", 2024, "Ciencia de datos", "publicacion"),
        ("Fuera de la vista por el tipo", 2024, "Inteligencia artificial", "proyecto"),
    ]
    for i, (title, year, line, kind) in enumerate(datos):
        db_session.add(Product(
            owner_id=owner.id, school="ECMC", type=kind, title=title, authors=["Ana Morales", "Luis Paredes"],
            year=year, research_line=line, status="verificado", source="orcid",
            doi=f"10.1000/ia-{i}" if kind == "publicacion" else None,
            venue="Revista de prueba" if kind == "publicacion" else None,
            project_code="ECMC-IA-1" if kind == "proyecto" else None,
            project_status="activo" if kind == "proyecto" else None,
        ))
    db_session.commit()
    listado = client.get(CATALOGO, params={**VISTA, "limit": 100}).json()
    return [item["title"] for item in listado["items"]]


def _descargar(fmt, params=VISTA):
    response = client.get(EXPORT, params={**params, "format": fmt})
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].startswith("attachment;")
    return response


def test_cp01_csv_coincide_con_la_vista(vista):
    """CP-01 · CA31 y CA32 (CSV): las mismas obras de la pantalla, en el mismo orden, con tildes y eñes."""
    response = _descargar("csv")
    assert response.headers["content-type"].startswith("text/csv")
    filas = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))

    assert len(vista) == 3
    assert [fila["Título"] for fila in filas] == vista
    assert {fila["Tipo"] for fila in filas} == {"Publicación"}
    assert filas[0]["Autores"] == "Ana Morales; Luis Paredes"
    assert "Aprendizaje profundo: ñandúes y cóndores" in [fila["Título"] for fila in filas]


def test_cp02_excel_coincide_con_la_vista(vista):
    """CP-02 · CA31 y CA32 (Excel): el libro abre, su hoja «Producción» trae las mismas obras y el año
    queda como número."""
    response = _descargar("xlsx")
    hoja = load_workbook(io.BytesIO(response.content))["Producción"]
    filas = list(hoja.iter_rows(values_only=True))
    cabecera = list(filas[0])
    titulo, anio = cabecera.index("Título"), cabecera.index("Año")

    assert [fila[titulo] for fila in filas[1:]] == vista
    assert all(isinstance(fila[anio], int) for fila in filas[1:])


def test_cp03_pdf_coincide_con_la_vista(vista):
    """CP-03 · CA31 y CA32 (PDF): el documento abre, dice cuántas obras trae y qué filtros se usaron,
    y lista cada obra de la vista y ninguna otra."""
    response = _descargar("pdf")
    assert response.content.startswith(b"%PDF")
    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        texto = " ".join((page.extract_text() or "") for page in pdf.pages)
    texto = " ".join(texto.split())

    assert "3 obra(s)" in texto
    assert "Inteligencia artificial" in texto and "2022" in texto
    for titulo in vista:
        # El PDF parte los títulos largos en varias líneas de la celda: basta con su inicio.
        assert " ".join(titulo.split()[:3]) in texto
    assert "Fuera de la vista" not in texto


def test_cp04_los_tres_formatos_traen_las_mismas_obras(vista):
    """CP-04 · CA32: el CSV, el Excel y el PDF de la misma vista coinciden entre sí."""
    csv_titulos = [f["Título"] for f in csv.DictReader(io.StringIO(_descargar("csv").content.decode("utf-8-sig")))]
    hoja = list(load_workbook(io.BytesIO(_descargar("xlsx").content))["Producción"].iter_rows(values_only=True))
    xlsx_titulos = [fila[list(hoja[0]).index("Título")] for fila in hoja[1:]]
    with pdfplumber.open(io.BytesIO(_descargar("pdf").content)) as pdf:
        pdf_texto = " ".join(" ".join((p.extract_text() or "") for p in pdf.pages).split())

    assert csv_titulos == xlsx_titulos == vista
    assert all(" ".join(t.split()[:3]) in pdf_texto for t in vista)


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_cp05_nombre_del_archivo_segun_el_contrato(vista, fmt):
    """CP-05 · Contrato de HU11: «simapci-produccion-AAAAMMDD.<ext>» en filename y filename*."""
    disposicion = _descargar(fmt).headers["content-disposition"]
    assert re.fullmatch(
        rf'attachment; filename="simapci-produccion-\d{{8}}\.{fmt}"; '
        rf"filename\*=UTF-8''simapci-produccion-\d{{8}}\.{fmt}",
        disposicion,
    ), disposicion


def test_cp06_la_fecha_del_nombre_es_la_de_ecuador(vista, monkeypatch):
    """CP-06 · Contrato de HU11 (sección 2): la fecha del nombre es la de America/Guayaquil. Una
    descarga del 13/12 a las 21:00 en Ecuador (14/12 a las 02:00 UTC) se llama ...-20261213, y el
    PDF dice que se generó ese mismo día."""
    noche_en_ecuador = datetime(2026, 12, 14, 2, 0, tzinfo=timezone.utc)

    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return noche_en_ecuador.astimezone(tz) if tz else noche_en_ecuador.replace(tzinfo=None)

    monkeypatch.setattr(catalog_export, "datetime", Reloj)
    disposicion = _descargar("csv").headers["content-disposition"]
    assert 'filename="simapci-produccion-20261213.csv"' in disposicion
    with pdfplumber.open(io.BytesIO(_descargar("pdf").content)) as pdf:
        assert "Generado el 13/12/2026" in pdf.pages[0].extract_text()
