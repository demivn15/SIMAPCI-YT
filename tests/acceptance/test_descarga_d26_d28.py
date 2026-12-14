"""
Correcciones de la descarga del catálogo (HU11) - D-26, D-27 y D-28.

- D-26: el PDF usaba las fuentes core de fpdf2 (solo latin-1) y cambiaba por «?» el griego, el
  cirílico y signos como ™ o ′: 11 de las 1015 obras de la base consolidada. Ahora usa DejaVu Sans.
- D-27: la descarga no traía los campos del formato oficial de proyecto que pidió el cliente
  (financiamiento, fechas, grupo, campo CINE, red, enfoque intercultural e integrantes).
- D-28: el CORS no exponía Content-Disposition, así que el navegador no podía leer el nombre del
  archivo que envía el servidor (con la fecha de Ecuador, D-22) y usaba uno propio.
"""

import csv
import io
from datetime import date

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app
from app.models.product import Product
from app.models.user import User

client = TestClient(app)
EXPORT = "/api/v1/products/catalog/export"

TITULOS = [
    "Теорема Роте о неподвижной точке",            # cirílico
    "ψ-weighted Cauchy-Riemann operators",          # griego
    "β-lactamasas de espectro extendido",
    "A Bijective Proof of Good′s Inversion",         # prima
    "Swarm Algorithm™ for 3D Structures",           # marca registrada
    "Lateral confinement of high‐impedance waves",  # guion U+2010
]


@pytest.fixture
def owner(db_session):
    user = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(user)
    db_session.flush()
    return user


def _publicacion(owner, title, i):
    return Product(owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=["Ana Morales"],
                   year=2024, research_line="Ciencia de datos", status="verificado", source="orcid",
                   doi=f"10.1000/u-{i}", venue="Revista")


def _texto_pdf(contenido: bytes) -> str:
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def test_d26_el_pdf_conserva_el_griego_el_cirilico_y_los_signos(owner, db_session):
    for i, titulo in enumerate(TITULOS):
        db_session.add(_publicacion(owner, titulo, i))
    db_session.add(_publicacion(owner, "Monitoring​ Older Adults‪ Health‬", 99))
    db_session.commit()

    respuesta = client.get(EXPORT, params={"format": "pdf"})
    assert respuesta.status_code == 200
    texto = _texto_pdf(respuesta.content)
    for palabra in ("Теорема", "ψ-weighted", "β-lactamasas", "Good′s", "Algorithm™", "high‐impedance"):
        assert palabra in texto
    assert "???" not in texto
    assert "Monitoring Older Adults Health" in texto.replace("\n", " ")


def _proyecto(owner):
    return Product(
        owner_id=owner.id, school="ECMC", type="proyecto", title="Optimización de rutas en Urcuquí",
        authors=["Ana Morales"], year=2026, research_line="Computación científica", status="verificado",
        source="manual", project_code="ECMC-2026-07", project_status="activo",
        funding_type="cooperacion", funding_entity="SENESCYT", start_date=date(2026, 3, 1),
        end_date=date(2027, 2, 28), research_group="Análisis Numérico y Ciencias de los Datos",
        cine_field="Matemáticas", in_network=True, network_description="Red de transporte andina",
        intercultural_approach=False, intercultural_description=None,
        members=[{"name": "Luis Paredes", "role": "Coinvestigador", "institution": "Yachay Tech"},
                 {"name": "Pía Torres", "role": None, "institution": None}],
    )


ESPERADO = {
    "Tipo de financiamiento": "Cooperación interinstitucional",
    "Entidad financiadora": "SENESCYT",
    "Fecha de inicio": "2026-03-01",
    "Fecha de fin": "2027-02-28",
    "Grupo de investigación": "Análisis Numérico y Ciencias de los Datos",
    "Campo CINE": "Matemáticas",
    "En red": "Sí",
    "Descripción de la red": "Red de transporte andina",
    "Enfoque intercultural": "No",
    "Descripción del enfoque intercultural": "",
    "Integrantes": "Luis Paredes (Coinvestigador, Yachay Tech); Pía Torres",
}


def test_d27_el_csv_trae_el_formato_oficial_de_proyecto(owner, db_session):
    db_session.add(_proyecto(owner))
    db_session.commit()
    texto = client.get(EXPORT, params={"format": "csv"}).content.decode("utf-8-sig")
    fila = next(csv.DictReader(io.StringIO(texto)))
    assert {columna: fila[columna] for columna in ESPERADO} == ESPERADO
    assert fila["Código del proyecto"] == "ECMC-2026-07"  # las columnas de antes siguen igual


def test_d27_el_excel_trae_el_formato_oficial_de_proyecto(owner, db_session):
    db_session.add(_proyecto(owner))
    db_session.commit()
    hoja = load_workbook(io.BytesIO(client.get(EXPORT, params={"format": "xlsx"}).content)).active
    cabecera, valores = [c.value for c in hoja[1]], [c.value for c in hoja[2]]
    fila = dict(zip(cabecera, valores))
    assert {columna: fila[columna] or "" for columna in ESPERADO} == ESPERADO
    assert cabecera[:3] == ["Tipo", "Título", "Autores"]  # el orden de antes no se movió


def test_d28_el_navegador_puede_leer_el_nombre_del_archivo(owner, db_session):
    db_session.add(_publicacion(owner, "Una obra", 1))
    db_session.commit()
    respuesta = client.get(EXPORT, params={"format": "csv"}, headers={"Origin": "http://localhost:5173"})
    assert respuesta.status_code == 200
    assert "content-disposition" in respuesta.headers.get("access-control-expose-headers", "").lower()
    assert respuesta.headers["content-disposition"].startswith('attachment; filename="simapci-produccion-')
