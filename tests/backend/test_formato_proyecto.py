"""
Formato oficial de proyecto (pedido del cliente, migración 0010).

El registro de un proyecto toma los datos del «FORMULARIO Registro inicio proyectos» de la
Dirección de Investigación: director, grupo de investigación, red, enfoque intercultural,
campo CINE, tipo de investigación oficial, fechas de inicio y fin (de 6 a 24 meses),
integrantes con su rol y resumen de máximo 200 palabras.

Todo es opcional (el registro de antes sigue funcionando), pero lo que se indica cumple las
reglas del formulario. Tampoco se guarda la cédula ni el correo de los integrantes, porque el
detalle del proyecto es público.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import app
from app.models.product import RESEARCH_TYPES, Product
from app.models.project_format import CINE_FIELDS, PROJECT_MEMBER_ROLES, RESEARCH_GROUPS, duration_months
from app.services.ldap_service import LDAPService

URL = "/api/v1/products"
PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROYECTO = {
    "type": "proyecto",
    "title": "Modelos de aprendizaje profundo para la conducción autónoma en vías andinas",
    "authors": ["Hubert Farnsworth", "Ana Morales"],
    "year": 2026,
    "research_line": "Inteligencia artificial",
    "research_type": "aplicada",
    "project_code": "ECMC-INV-2026-01",
    "project_status": "activo",
    "principal_investigator": "Hubert Farnsworth",
    "research_group": "Deep Learning, Autonomous Driving, Robotics and Computer Vision",
    "in_network": True,
    "network_description": "Red Ecuatoriana de Inteligencia Artificial (nacional)",
    "intercultural_approach": False,
    "cine_field": "Ciencias computacionales",
    "start_date": "2026-01-01",
    "end_date": "2027-12-31",
    "members": [
        {"name": "Hubert Farnsworth", "role": "Director", "institution": "Yachay Tech"},
        {"name": "Ana Morales", "role": "Estudiante de pregrado", "institution": "Yachay Tech"},
    ],
    "abstract": "Se entrenarán modelos de visión para detectar obstáculos en carreteras de montaña.",
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: {
            "username": username, "full_name": "Hubert Farnsworth", "email": "professor@planetexpress.com",
        }),
    )
    client = TestClient(app)
    assert client.post("/api/v1/auth/login", json={"username": "professor", "password": "x"}).status_code == 200
    return client


# --- Listas oficiales de la plantilla ------------------------------------------------------

def test_listas_oficiales_de_la_plantilla():
    assert RESEARCH_TYPES == ("aplicada", "basica", "desarrollo_experimental", "innovacion_tecnologica", "formativa")
    assert len(RESEARCH_GROUPS) == 20
    assert len(CINE_FIELDS) == 110
    assert PROJECT_MEMBER_ROLES[0] == "Director" and len(PROJECT_MEMBER_ROLES) == 9
    # Sin espacios sobrantes (la plantilla traía uno al final de un grupo).
    assert all(item == item.strip() for item in RESEARCH_GROUPS + CINE_FIELDS + PROJECT_MEMBER_ROLES)


@pytest.mark.parametrize(
    ("inicio", "fin", "meses"),
    [("2026-01-01", "2027-12-31", 24), ("2026-01-01", "2026-07-01", 6), ("2026-03-15", "2026-09-14", 6)],
)
def test_duracion_en_meses(inicio, fin, meses):
    from datetime import date

    assert duration_months(date.fromisoformat(inicio), date.fromisoformat(fin)) == meses


# --- Registro del proyecto -----------------------------------------------------------------

def test_proyecto_con_el_formato_oficial_se_guarda_completo(client, db_session):
    response = client.post(URL, json=PROYECTO)

    assert response.status_code == 201, response.text
    body = response.json()
    for field in ("research_type", "research_group", "in_network", "network_description", "cine_field",
                  "start_date", "end_date", "members"):
        assert body[field] == PROYECTO[field]
    # El año de fin sale de la fecha de fin.
    assert body["end_year"] == 2027
    saved = db_session.get(Product, body["id"])
    assert saved.members[1] == {"name": "Ana Morales", "role": "Estudiante de pregrado", "institution": "Yachay Tech"}


def test_el_formato_es_opcional(client):
    """Un proyecto sin los campos nuevos se registra como antes."""
    minimo = {key: PROYECTO[key] for key in ("type", "title", "authors", "year", "research_line", "project_code",
                                             "project_status")}

    response = client.post(URL, json=minimo)

    assert response.status_code == 201
    body = response.json()
    assert (body["research_group"], body["cine_field"], body["start_date"], body["members"]) == (None, None, None, None)


def test_no_se_guarda_cedula_ni_correo_de_los_integrantes(client, db_session):
    integrantes = [{"name": "Ana Morales", "role": "Codirector", "cedula": "1700000000", "email": "ana@yachaytech.edu.ec"}]

    body = client.post(URL, json={**PROYECTO, "members": integrantes}).json()

    assert body["members"] == [{"name": "Ana Morales", "role": "Codirector", "institution": None}]
    assert db_session.get(Product, body["id"]).members == [{"name": "Ana Morales", "role": "Codirector", "institution": None}]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("research_type", "teorica"),
        ("research_group", "Grupo inventado"),
        ("cine_field", "Astrología"),
        ("members", [{"name": "Ana Morales", "role": "Jefa"}]),
        ("members", [{"name": "   ", "role": "Director"}]),
    ],
)
def test_valores_fuera_de_las_listas_oficiales_se_rechazan(client, field, value):
    response = client.post(URL, json={**PROYECTO, field: value})

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("inicio", "fin"),
    [
        ("2026-01-01", "2026-06-10"),  # 5 meses
        ("2026-01-01", "2028-02-01"),  # 25 meses
        ("2026-06-01", "2026-01-01"),  # termina antes de empezar
    ],
)
def test_duracion_fuera_de_6_a_24_meses_se_rechaza(client, inicio, fin):
    response = client.post(URL, json={**PROYECTO, "start_date": inicio, "end_date": fin})

    assert response.status_code == 422


def test_la_fecha_de_inicio_debe_ser_del_anio_de_inicio(client):
    response = client.post(URL, json={**PROYECTO, "year": 2025})

    assert response.status_code == 422


def test_la_fecha_de_fin_debe_coincidir_con_el_anio_de_fin(client):
    response = client.post(URL, json={**PROYECTO, "end_year": 2026})

    assert response.status_code == 422


def test_red_o_enfoque_intercultural_sin_descripcion_se_rechaza(client):
    sin_red = client.post(URL, json={**PROYECTO, "in_network": True, "network_description": "  "})
    sin_enfoque = client.post(URL, json={**PROYECTO, "intercultural_approach": True, "intercultural_description": None})

    assert sin_red.status_code == 422
    assert sin_enfoque.status_code == 422


def test_descripcion_sin_marcar_si_no_se_guarda(client):
    body = client.post(URL, json={**PROYECTO, "in_network": False, "intercultural_approach": None,
                                  "intercultural_description": "Saberes ancestrales"}).json()

    assert (body["network_description"], body["intercultural_description"]) == (None, None)


def test_resumen_del_proyecto_de_maximo_200_palabras(client):
    largo = " ".join(["palabra"] * 201)

    proyecto = client.post(URL, json={**PROYECTO, "abstract": largo})
    obra = client.post(URL, json={"type": "publicacion", "title": "Obra", "authors": ["A"], "year": 2025,
                                  "research_line": "Ciencia de datos", "abstract": largo})

    assert proyecto.status_code == 422
    assert obra.status_code == 201


def test_obra_no_guarda_campos_del_formato_de_proyecto(client):
    obra = {"type": "publicacion", "title": "Obra", "authors": ["A"], "year": 2025, "research_line": "Ciencia de datos"}
    campos = {key: PROYECTO[key] for key in ("research_group", "in_network", "network_description", "cine_field",
                                             "start_date", "end_date", "members")}

    body = client.post(URL, json={**obra, **campos}).json()

    assert all(body[key] is None for key in campos)


def test_detalle_publico_muestra_el_formato_del_proyecto(client, db_session):
    product_id = client.post(URL, json=PROYECTO).json()["id"]
    db_session.get(Product, product_id).status = "verificado"
    db_session.commit()

    body = client.get(f"{URL}/catalog/{product_id}").json()

    assert body["research_group"] == PROYECTO["research_group"]
    assert body["cine_field"] == "Ciencias computacionales"
    assert (body["start_date"], body["end_date"]) == ("2026-01-01", "2027-12-31")
    assert [member["role"] for member in body["members"]] == ["Director", "Estudiante de pregrado"]


# --- Migración 0010 ------------------------------------------------------------------------

def _config(url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def test_migracion_convierte_el_tipo_de_investigacion_a_la_lista_oficial(tmp_path):
    url = f"sqlite:///{(tmp_path / 'migrada.db').as_posix()}"
    config = _config(url)
    engine = create_engine(url)
    command.upgrade(config, "0009")
    with engine.begin() as conn:
        for number, research_type in enumerate(("teorica", "empirica", "desarrollo_tecnologico", None)):
            conn.execute(
                text("INSERT INTO products (id, owner_id, school, type, title, authors, year, research_line, research_type) "
                     "VALUES (:id, 'u', 'ECMC', 'publicacion', 'T', '[\"A\"]', 2025, 'Ciencia de datos', :rt)"),
                {"id": f"p{number}", "rt": research_type},
            )

    command.upgrade(config, "0010")
    with engine.connect() as conn:
        tras_subir = dict(conn.execute(text("SELECT id, research_type FROM products")).all())
        columnas = {row[1] for row in conn.execute(text("PRAGMA table_info(products)"))}
    command.downgrade(config, "0009")
    with engine.connect() as conn:
        tras_bajar = dict(conn.execute(text("SELECT id, research_type FROM products")).all())
        columnas_bajadas = {row[1] for row in conn.execute(text("PRAGMA table_info(products)"))}
    engine.dispose()

    assert tras_subir == {"p0": "basica", "p1": None, "p2": "desarrollo_experimental", "p3": None}
    assert {"research_group", "cine_field", "start_date", "end_date", "members"} <= columnas
    assert tras_bajar == {"p0": "teorica", "p1": None, "p2": "desarrollo_tecnologico", "p3": None}
    assert "members" not in columnas_bajadas
