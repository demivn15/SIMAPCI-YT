"""
Pestaña Colaboraciones: filtro de departamento, líneas «Por clasificar» y periodos por defecto.

Escuela de prueba (todas las obras «verificado»):
    W1 2016 Ana+Luis+Pía  Ciencia de datos         UPC, Yachay   EC, ES
    W2 2010 Ana+Eva       Por clasificar
    W3 2024 Luis+Pía      Inteligencia artificial
    W4 2008 Ana           Por clasificar
    W5 2021 Eva+Luis      Ciencia de datos
Departamentos: Ana Matemáticas, Luis y Pía Computación, Eva Desarrollo Humano.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User

client = TestClient(app)
URL = "/api/v1/metrics"

CD = "Ciencia de datos"
IA = "Inteligencia artificial"
SIN_LINEA = "Por clasificar"
MATE = {"department": "Matemáticas"}
COMPU = {"department": "Computación"}


def _user(db, username, name, department):
    user = User(username=username, email=f"{username}@yachaytech.edu.ec", full_name=name,
                department=department, role="professor")
    db.add(user)
    db.flush()
    return user


def _product(db, owner, title, year, authors, line, **metrics):
    product = Product(
        owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=authors,
        year=year, research_line=line, status="verificado", source="manual",
    )
    db.add(product)
    db.flush()
    if metrics:
        db.add(ProductBibliometrics(product_id=product.id, **metrics))


@pytest.fixture
def escuela(db_session):
    ana = _user(db_session, "ana", "Ana Morales", "Matemáticas")
    luis = _user(db_session, "luis", "Luis Paredes", "Computación")
    _user(db_session, "pia", "Pía Torres", "Computación")
    eva = _user(db_session, "eva", "Eva Ruiz", "Desarrollo Humano")
    _product(db_session, ana, "W1", 2016, ["Ana Morales", "Luis Paredes", "Pía Torres"], CD,
             institutions=["UPC", "Universidad Yachay Tech"], countries=["EC", "ES"])
    _product(db_session, ana, "W2", 2010, ["Ana Morales", "Eva Ruiz"], SIN_LINEA)
    _product(db_session, luis, "W3", 2024, ["Luis Paredes", "Pía Torres"], IA)
    _product(db_session, ana, "W4", 2008, ["Ana Morales"], SIN_LINEA)
    _product(db_session, eva, "W5", 2021, ["Eva Ruiz", "Luis Paredes"], CD)
    db_session.commit()


def _get(path, **params):
    response = client.get(f"{URL}{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _nombres(nodes, key="full_name"):
    return sorted(node[key] for node in nodes)


# ---------------------------------------------------------------------------
# Filtro de departamento: solo sus profesores y las relaciones entre ellos
# ---------------------------------------------------------------------------

def test_coautoria_con_departamento_solo_muestra_sus_profesores(escuela):
    data = _get("/networks/coauthorship", **MATE)
    # W1 pasa el filtro por Ana, pero Luis y Pía (Computación) no entran a la red,
    # ni su relación Luis–Pía.
    assert _nombres(data["nodes"]) == ["Ana Morales"]
    assert data["edges"] == []

    data = _get("/networks/coauthorship", **COMPU)
    assert _nombres(data["nodes"]) == ["Luis Paredes", "Pía Torres"]
    assert [edge["weight"] for edge in data["edges"]] == [2]  # W1 y W3


def test_tabla_de_centralidades_con_departamento(escuela):
    data = _get("/network", **COMPU)
    assert _nombres(data["professors"]) == ["Luis Paredes", "Pía Torres"]
    assert (data["summary"]["nodes"], data["summary"]["edges"]) == (2, 1)


def test_redes_externas_y_de_lineas_con_departamento(escuela):
    data = _get("/networks/institutions", min_count=1, **MATE)
    profesores = [n for n in data["nodes"] if n["kind"] == "professor"]
    assert _nombres(profesores, "label") == ["Ana Morales"]
    assert [n["label"] for n in data["nodes"] if n["kind"] == "institution"] == ["UPC"]

    data = _get("/networks/countries", **MATE)
    assert _nombres([n for n in data["nodes"] if n["kind"] == "professor"], "label") == ["Ana Morales"]

    # Con Computación: Luis y Pía publican en las dos líneas; Eva (W5) no cuenta.
    data = _get("/networks/research-lines", **COMPU)
    assert {n["label"]: n["professors"] for n in data["nodes"]} == {CD: 2, IA: 2}
    assert [edge["weight"] for edge in data["edges"]] == [2]


def test_metricas_por_profesor_siguen_acreditando_coautores(escuela):
    """CA25 no cambia: en la lista de docentes, el coautor de otro departamento suma la obra."""
    items = _get("/professors", **MATE)["items"]
    assert {item["full_name"]: item["products"] for item in items} == {
        "Ana Morales": 3, "Eva Ruiz": 1, "Luis Paredes": 1, "Pía Torres": 1,
    }
    profesor = next(item for item in items if item["full_name"] == "Luis Paredes")
    assert client.get(f"{URL}/professors/{profesor['id']}", params=MATE).status_code == 200


# ---------------------------------------------------------------------------
# «Por clasificar» no es una línea
# ---------------------------------------------------------------------------

def test_red_de_lineas_sin_por_clasificar(escuela):
    data = _get("/networks/research-lines")
    assert {n["label"]: n["products"] for n in data["nodes"]} == {CD: 2, IA: 1}
    assert all(SIN_LINEA not in (edge["source"], edge["target"]) for edge in data["edges"])


def test_linea_principal_prefiere_la_clasificada(escuela):
    lineas = {n["full_name"]: n["main_research_line"] for n in _get("/networks/coauthorship")["nodes"]}
    # Ana tiene 2 obras «Por clasificar» y 1 de Ciencia de datos.
    assert lineas["Ana Morales"] == CD


# ---------------------------------------------------------------------------
# Periodos por defecto: ninguna obra queda fuera
# ---------------------------------------------------------------------------

def test_periodos_por_defecto_incluyen_obras_antiguas(escuela):
    periods = _get("/networks/periods")["periods"]
    assert [p["label"] for p in periods] == ["2008–2018", "2019–2022", "2023–2026"]
    assert sum(p["products"] for p in periods) == 5


def test_periodos_se_ajustan_al_filtro_de_anios(escuela):
    periods = _get("/networks/periods", year_from=2005, year_to=2012)["periods"]
    assert [(p["label"], p["products"]) for p in periods] == [("2008–2012", 2)]

    periods = _get("/networks/periods", year_from=2020)["periods"]
    assert [(p["label"], p["products"]) for p in periods] == [("2020–2022", 1), ("2023–2026", 1)]

    periods = _get("/networks/periods", year_from=2030, year_to=2032)["periods"]
    assert [(p["label"], p["products"]) for p in periods] == [("2030–2032", 0)]


def test_periodos_elegidos_se_respetan(escuela):
    periods = _get("/networks/periods", periods="2010-2016")["periods"]
    assert [(p["label"], p["products"]) for p in periods] == [("2010–2016", 2)]
