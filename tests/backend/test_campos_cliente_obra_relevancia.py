"""
Cambios pedidos por el cliente en la revisión del proyecto (migración 0008):

- «Obra de relevancia» en vez de «publicación», con subtipo (artículo, capítulo de libro,
  proceedings…) y los datos de la edición.
- Línea de investigación «Otra», con el texto que escribe el profesor.
- Tipo de investigación (lista oficial desde la migración 0010) y tipo de afiliación.
- Formato de proyecto: investigador principal, año de fin y financiamiento.
- Registro manual completo: lo que se registra a mano (incluidos cuartil y citas) se refleja en
  el catálogo y en las estadísticas, igual que lo cargado desde la base consolidada.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.services.ldap_service import LDAPService
from app.services.product_service import MANUAL_METRICS_SOURCE

URL = "/api/v1/products"

OBRA = {
    "type": "publicacion",
    "work_type": "capitulo_libro",
    "title": "Redes neuronales para el monitoreo de cultivos andinos",
    "authors": ["Hubert Farnsworth", "Ana Morales"],
    "year": 2025,
    "research_line": "Inteligencia artificial",
    "research_type": "aplicada",
    "affiliation_type": "yachay_y_otra",
    "doi": "10.1007/978-3-031-00001-1_7",
    "venue": "Advances in Computing for Agriculture",
    "issn": "2194-5357",
    "publisher": "Springer",
    "volume": "12",
    "issue": "3",
    "pages": "101-118",
    "sjr_quartile": "Q2",
    "citations": 4,
}
PROYECTO = {
    "type": "proyecto",
    "title": "Optimización de rutas de transporte público en Imbabura",
    "authors": ["Hubert Farnsworth", "Luis Paredes"],
    "year": 2024,
    "research_line": "Ecuaciones diferenciales, análisis matemático, modelamiento y optimización",
    "research_type": "desarrollo_experimental",
    "affiliation_type": "solo_yachay",
    "project_code": "ecmc-inv-2024-11",
    "project_status": "activo",
    "principal_investigator": "Hubert Farnsworth",
    "end_year": 2026,
    "funding_type": "externo",
    "funding_entity": "SENESCYT",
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


def _verify(db, product_id):
    """El Comité aprueba la obra (aquí directo en la BD; el flujo de revisión tiene sus pruebas)."""
    db.get(Product, product_id).status = "verificado"
    db.commit()


# --- Obra de relevancia ------------------------------------------------------------------

def test_obra_completa_se_guarda_con_subtipo_edicion_e_indicadores(client, db_session):
    response = client.post(URL, json=OBRA)

    assert response.status_code == 201, response.text
    body = response.json()
    for field in ("work_type", "research_type", "affiliation_type", "issn", "publisher", "volume", "issue", "pages"):
        assert body[field] == OBRA[field]

    saved = db_session.get(Product, body["id"])
    assert (saved.work_type, saved.publisher, saved.pages) == ("capitulo_libro", "Springer", "101-118")
    # Cuartil y citas van a los indicadores, marcados como escritos por el profesor.
    metrics = db_session.get(ProductBibliometrics, body["id"])
    assert (metrics.sjr_quartile, metrics.citations, metrics.data_source) == ("Q2", 4, MANUAL_METRICS_SOURCE)


def test_obra_sin_indicadores_no_crea_fila_de_indicadores(client, db_session):
    obra = {key: value for key, value in OBRA.items() if key not in ("sjr_quartile", "citations")}

    body = client.post(URL, json=obra).json()

    assert db_session.get(ProductBibliometrics, body["id"]) is None


def test_los_campos_nuevos_son_opcionales(client):
    """El registro de antes (sin los campos nuevos) sigue funcionando."""
    minima = {key: OBRA[key] for key in ("type", "title", "authors", "year", "research_line")}

    response = client.post(URL, json=minima)

    assert response.status_code == 201
    assert response.json()["work_type"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("work_type", "tesis"),
        ("research_type", "cuantica"),
        ("research_type", "empirica"),  # lista anterior a la oficial
        ("affiliation_type", "yachay"),
        ("sjr_quartile", "Q5"),
        ("citations", -1),
    ],
)
def test_valores_fuera_de_catalogo_se_rechazan(client, field, value):
    response = client.post(URL, json={**OBRA, field: value})

    assert response.status_code == 422


def test_obra_no_guarda_campos_de_proyecto(client):
    body = client.post(URL, json={**OBRA, "principal_investigator": "X", "end_year": 2030, "funding_type": "interno"}).json()

    assert (body["principal_investigator"], body["end_year"], body["funding_type"]) == (None, None, None)


# --- Línea de investigación «Otra» ----------------------------------------------------------

def test_linea_otra_guarda_el_texto_escrito(client, db_session):
    response = client.post(URL, json={**OBRA, "research_line": "Otra", "research_line_other": "  Bioinformática  "})

    assert response.status_code == 201
    assert response.json()["research_line"] == "Bioinformática"
    assert db_session.get(Product, response.json()["id"]).research_line == "Bioinformática"


def test_linea_otra_sin_texto_se_rechaza(client):
    for other in (None, "", "   "):
        response = client.post(URL, json={**OBRA, "research_line": "Otra", "research_line_other": other})
        assert response.status_code == 422


def test_linea_otra_que_coincide_con_una_oficial_usa_la_oficial(client):
    response = client.post(URL, json={**OBRA, "research_line": "Otra", "research_line_other": "ciencia de datos"})

    assert response.json()["research_line"] == "Ciencia de datos"


def test_linea_inventada_sin_elegir_otra_sigue_rechazandose(client):
    response = client.post(URL, json={**OBRA, "research_line": "Robótica submarina"})

    assert response.status_code == 422


def test_catalogo_filtra_otras_lineas(client, db_session):
    oficial = client.post(URL, json={**OBRA, "doi": None}).json()
    otra = client.post(URL, json={**OBRA, "doi": None, "title": "Modelos de epidemias",
                                  "research_line": "Otra", "research_line_other": "Epidemiología"}).json()
    _verify(db_session, oficial["id"])
    _verify(db_session, otra["id"])

    body = client.get(f"{URL}/catalog", params={"research_line": "Otra"}).json()

    assert [item["id"] for item in body["items"]] == [otra["id"]]
    assert body["items"][0]["research_line"] == "Epidemiología"
    assert body["items"][0]["work_type"] == "capitulo_libro"


# --- Formato de proyecto ------------------------------------------------------------------

def test_proyecto_guarda_su_formato_y_vacia_campos_de_obra(client, db_session):
    response = client.post(URL, json={**PROYECTO, "work_type": "articulo", "issn": "1234-5678", "sjr_quartile": "Q1"})

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["principal_investigator"] == "Hubert Farnsworth"
    assert (body["end_year"], body["funding_type"], body["funding_entity"]) == (2026, "externo", "SENESCYT")
    assert (body["work_type"], body["issn"]) == (None, None)
    assert db_session.get(ProductBibliometrics, body["id"]) is None


def test_proyecto_que_termina_antes_de_empezar_se_rechaza(client):
    response = client.post(URL, json={**PROYECTO, "end_year": 2023})

    assert response.status_code == 422


def test_financiamiento_fuera_de_catalogo_se_rechaza(client):
    response = client.post(URL, json={**PROYECTO, "funding_type": "privado"})

    assert response.status_code == 422


# --- Registro manual reflejado en las estadísticas -------------------------------------------

def test_obra_registrada_a_mano_suma_en_las_estadisticas(client, db_session):
    product_id = client.post(URL, json=OBRA).json()["id"]
    _verify(db_session, product_id)

    overview = client.get("/api/v1/metrics/overview").json()

    assert overview["total_products"] == 1
    assert overview["citations_total"] == 4
    assert overview["quartiles"]["Q2"] == 1
    assert overview["contribution_types"] == [{"contribution_type": "capitulo_libro", "count": 1}]
    assert overview["research_lines"] == [{"research_line": "Inteligencia artificial", "count": 1}]


def test_filtros_de_metricas_usan_subtipo_y_afiliacion_de_la_obra(client, db_session):
    product_id = client.post(URL, json=OBRA).json()["id"]
    _verify(db_session, product_id)
    externa = client.post(URL, json={**OBRA, "doi": None, "title": "Otra obra", "work_type": "articulo",
                                     "affiliation_type": "otra_institucion"}).json()["id"]
    _verify(db_session, externa)

    yachay = client.get("/api/v1/metrics/overview", params={"affiliation": "yachay"}).json()
    capitulos = client.get("/api/v1/metrics/overview", params={"contribution_type": "capitulo_libro"}).json()
    opciones = client.get("/api/v1/metrics/filters").json()

    assert yachay["total_products"] == 1
    assert capitulos["total_products"] == 1
    assert {o["value"] for o in opciones["contribution_types"]} == {"capitulo_libro", "articulo"}
