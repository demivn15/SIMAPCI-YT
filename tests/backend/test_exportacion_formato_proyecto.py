"""
Descarga del catálogo (HU11) con el formato oficial de proyecto (migración 0010).

El archivo trae los datos del formulario de inicio de proyectos (director, fechas, grupo, campo
CINE, red, enfoque intercultural e integrantes) y el tipo de investigación con la lista oficial.
"""

import csv
import io
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services.export_service import HEADERS

client = TestClient(app)
EXPORT = "/api/v1/products/catalog/export"


@pytest.fixture
def proyecto(db_session):
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db_session.add(owner)
    db_session.flush()
    db_session.add(Product(
        owner_id=owner.id, school="ECMC", type="proyecto", title="Visión por computador en vías andinas",
        authors=["Ana Morales", "Luis Paredes"], year=2025, research_line="Inteligencia artificial",
        status="verificado", source="manual", research_type="innovacion_tecnologica",
        project_code="ECMC-INV-2025-07", project_status="activo", principal_investigator="Ana Morales",
        start_date=date(2025, 3, 1), end_date=date(2026, 8, 31), end_year=2026,
        research_group="Deep Learning, Autonomous Driving, Robotics and Computer Vision",
        cine_field="Ciencias computacionales", in_network=True, network_description="Red CEDIA",
        intercultural_approach=False,
        members=[{"name": "Ana Morales", "role": "Director", "institution": "Yachay Tech"},
                 {"name": "Luis Paredes", "role": None, "institution": None}],
    ))
    db_session.commit()


def test_el_csv_trae_el_formato_del_proyecto(proyecto):
    response = client.get(EXPORT, params={"format": "csv", "type": "proyecto"})

    assert response.status_code == 200, response.text
    fila = next(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert fila["Tipo de investigación"] == "Innovación tecnológica"
    assert fila["Director del proyecto"] == "Ana Morales"
    assert (fila["Fecha de inicio"], fila["Fin previsto"]) == ("2025-03-01", "2026-08-31")
    assert fila["Grupo de investigación"] == "Deep Learning, Autonomous Driving, Robotics and Computer Vision"
    assert fila["Campo detallado (CINE)"] == "Ciencias computacionales"
    assert (fila["Asociado a una red"], fila["Enfoque intercultural"]) == ("Sí: Red CEDIA", "No")
    assert fila["Integrantes"] == "Ana Morales (Director, Yachay Tech); Luis Paredes"


def test_los_encabezados_no_llevan_la_lista_anterior():
    assert "Investigador principal" not in HEADERS
    assert {"Director del proyecto", "Grupo de investigación", "Integrantes"} <= set(HEADERS)


def test_el_pdf_se_genera_con_un_proyecto_con_formato(proyecto):
    response = client.get(EXPORT, params={"format": "pdf", "type": "proyecto"})

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
