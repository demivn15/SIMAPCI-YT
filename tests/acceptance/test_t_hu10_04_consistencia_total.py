"""
T-HU10-04 (PGPCECMC-80) - HU10 «Ver la evolución de la producción de la Escuela»:
garantizar la consistencia del total ante nuevos registros.

«El total» del tablero son dos cifras que deben contar lo mismo:
  - overview.total_products (el total de la Escuela, GET /metrics/overview);
  - la suma de los totales por año del timeline (GET /metrics/timeline, CA28).

La invariante que se protege aquí —y que un registro nuevo no debe romper— es:

    overview.total_products
      == sum(item.total por año del timeline)
      == sum(todos los cuartiles del overview)        (cada obra cae en un solo cuartil)
      == sum(Q1+Q2+Q3+Q4+sin_cuartil de cada año)     (dentro del año también cuadra)

y, como el tablero es la producción *verificada* (igual que el catálogo), un registro nuevo:
  - en «cargado» no cambia el total (CP-02);
  - solo lo sube —exactamente en 1, en su año y su cuartil— cuando el consejo lo verifica (CP-03);
  - rechazado, nunca entra (CP-04).

El total cuenta obras, no autorías: una obra con varios coautores de la Escuela cuenta una sola
vez en el total, aunque sume para cada profesor en /metrics/professors (CP-05). La invariante se
mantiene también bajo filtros (CP-06).

Flujo real: se registra con sesión de profesor (POST /products) y se decide con sesión del
consejo (PATCH /products/{id}/review), sobre el directorio LDAP simulado. La base es la SQLite
en memoria de tests/conftest.py; el seed inicial se inserta como la producción ya consolidada.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from tests.support.directorio_ldap import (
    GRUPO_PROFESORES,
    PROFESOR,
    USUARIOS_POR_DEFECTO,
    instalar_directorio,
)

LOGIN_URL = "/api/v1/auth/login"
PRODUCTS_URL = "/api/v1/products"
OVERVIEW_URL = "/api/v1/metrics/overview"
TIMELINE_URL = "/api/v1/metrics/timeline"

CONSEJERO = {
    "uid": "cvasquez",
    "password": "Clave-Consejo-2026!",
    "cn": "Camilo Vásquez",
    "mail": "cvasquez@yachaytech.edu.ec",
    "groups": [GRUPO_PROFESORES],
}

# Un registro nuevo manual no trae indicadores (los calcula después el enriquecimiento de
# OpenAlex), así que al verificarse cae en «sin_cuartil». El año se elige en cada caso.
NUEVA_PUBLICACION = {
    "type": "publicacion",
    "title": "Esquemas conservativos para leyes de balance",
    "authors": ["María García"],
    "research_line": "Computación científica",
    "venue": "Applied Numerical Mathematics",
}


# --- Utilidades ------------------------------------------------------------------------------


def _sesion(usuario: dict) -> TestClient:
    cliente = TestClient(app)
    assert cliente.post(
        LOGIN_URL, json={"username": usuario["uid"], "password": usuario["password"]}
    ).status_code == 200
    return cliente


@pytest.fixture
def directorio(monkeypatch):
    return instalar_directorio(monkeypatch, (*USUARIOS_POR_DEFECTO, CONSEJERO))


@pytest.fixture
def consejo(directorio, db_session) -> User:
    """Cuenta del consejo con rol 'reviewer' creada ANTES de su primer login (el token lleva el
    rol que la cuenta tenía al entrar, defecto D-05)."""
    usuario = User(username=CONSEJERO["uid"], email=CONSEJERO["mail"], full_name=CONSEJERO["cn"], role="reviewer")
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)
    return usuario


@pytest.fixture
def profesor(directorio) -> TestClient:
    return _sesion(PROFESOR)


def _user(db, username, name):
    user = User(username=username, email=f"{username}@yachaytech.edu.ec", full_name=name)
    db.add(user)
    db.flush()
    return user


def _verificada(db, owner, title, year, authors, **metrics):
    product = Product(
        owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=authors,
        year=year, research_line="Ciencia de datos", status="verificado", source="manual",
    )
    db.add(product)
    db.flush()
    if metrics:
        db.add(ProductBibliometrics(product_id=product.id, **metrics))
    return product


@pytest.fixture
def base_consolidada(db_session):
    """Producción ya consolidada: 5 obras verificadas con cuartiles y años variados, más una
    pendiente que no debe contar. Una obra es de coautoría entre los dos profesores."""
    ana = _user(db_session, "ana", "Ana Morales")
    luis = _user(db_session, "luis", "Luis Paredes")
    _verificada(db_session, ana, "A", 2023, ["Ana Morales", "Luis Paredes"], citations=10, sjr_quartile="Q1")
    _verificada(db_session, ana, "B", 2023, ["Ana Morales"], citations=4, sjr_quartile="Q2")
    _verificada(db_session, luis, "C", 2024, ["Luis Paredes"], citations=3, sjr_quartile="Q3")
    _verificada(db_session, luis, "D", 2024, ["Luis Paredes"])  # sin indicadores -> sin_cuartil
    _verificada(db_session, ana, "E", 2025, ["Ana Morales"], citations=1, sjr_quartile="Q1")
    # Pendiente: no es producción consolidada, no cuenta.
    pendiente = Product(
        owner_id=ana.id, school="ECMC", type="publicacion", title="Pendiente", authors=["Ana Morales"],
        year=2025, research_line="Ciencia de datos", status="cargado", source="manual",
    )
    db_session.add(pendiente)
    db_session.commit()
    return {"ana": ana, "luis": luis, "verificadas": 5}


def _metricas(client: TestClient, **filtros):
    """Devuelve (overview, items del timeline) con los filtros dados."""
    params = filtros or None
    overview = client.get(OVERVIEW_URL, params=params).json()
    items = client.get(TIMELINE_URL, params=params).json()["items"]
    return overview, items


QUARTILES = ("Q1", "Q2", "Q3", "Q4", "sin_cuartil")


def _assert_total_cuadra(client: TestClient, **filtros) -> int:
    """La invariante del total; devuelve overview.total_products para encadenar comprobaciones."""
    overview, items = _metricas(client, **filtros)
    total = overview["total_products"]

    # 1. El total del overview es la suma de los totales por año del timeline.
    assert total == sum(item["total"] for item in items)
    # 2. Cada obra cae en un solo cuartil: el total es la suma de los cuartiles del overview.
    assert total == sum(overview["quartiles"].values())
    # 3. Dentro de cada año, el total del año es la suma de sus cuartiles.
    for item in items:
        assert item["total"] == sum(item[q] for q in QUARTILES)
    # 4. El desglose por cuartil del overview coincide con el acumulado del timeline.
    for q in QUARTILES:
        assert overview["quartiles"][q] == sum(item[q] for item in items)
    return total


def _registrar(cliente: TestClient, **cambios) -> str:
    respuesta = cliente.post(PRODUCTS_URL, json={**NUEVA_PUBLICACION, **cambios})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"]


def _decidir(consejero: TestClient, product_id: str, decision: str, reason: str | None = None):
    cuerpo = {"decision": decision}
    if reason:
        cuerpo["reason"] = reason
    respuesta = consejero.patch(f"{PRODUCTS_URL}/{product_id}/review", json=cuerpo)
    assert respuesta.status_code == 200, respuesta.text


# --- Casos de prueba -------------------------------------------------------------------------


def test_cp01_el_total_cuadra_con_su_desglose(base_consolidada):
    """CP-01 · La invariante se cumple sobre la producción consolidada: el total coincide con el
    timeline y con el desglose por cuartil, por año y en conjunto."""
    client = TestClient(app)
    assert _assert_total_cuadra(client) == base_consolidada["verificadas"]


def test_cp02_un_registro_sin_verificar_no_cambia_el_total(base_consolidada, profesor):
    """CP-02 · Registrar una obra nueva (queda «cargado») no toca el total ni el timeline: el
    tablero es la producción verificada."""
    client = TestClient(app)
    antes_overview, antes_items = _metricas(client)

    _registrar(profesor, year=2025)  # nace en estado «cargado»

    despues_overview, despues_items = _metricas(client)
    assert despues_overview["total_products"] == antes_overview["total_products"]
    assert despues_items == antes_items
    _assert_total_cuadra(client)


def test_cp03_al_verificarse_el_total_sube_exactamente_uno(base_consolidada, profesor, consejo):
    """CP-03 · Cuando el consejo verifica el registro, el total sube en 1, en el año correcto y en
    «sin_cuartil» (un registro nuevo no trae indicadores); la invariante se mantiene."""
    client = TestClient(app)
    total_antes = _assert_total_cuadra(client)
    _, items_antes = _metricas(client)
    en_2025_antes = next((i for i in items_antes if i["year"] == 2025), {"total": 0, "sin_cuartil": 0})

    product_id = _registrar(profesor, year=2025)
    _decidir(_sesion(CONSEJERO), product_id, "verificado")

    total_despues = _assert_total_cuadra(client)
    assert total_despues == total_antes + 1

    _, items_despues = _metricas(client)
    en_2025_despues = next(i for i in items_despues if i["year"] == 2025)
    assert en_2025_despues["total"] == en_2025_antes["total"] + 1
    assert en_2025_despues["sin_cuartil"] == en_2025_antes["sin_cuartil"] + 1


def test_cp04_un_registro_rechazado_no_entra_en_el_total(base_consolidada, profesor, consejo):
    """CP-04 · Un registro rechazado no se suma al total: queda fuera del catálogo y del tablero."""
    client = TestClient(app)
    total_antes = _assert_total_cuadra(client)

    product_id = _registrar(profesor, year=2025)
    _decidir(_sesion(CONSEJERO), product_id, "rechazado", reason="Fuera del alcance de la Escuela.")

    assert _assert_total_cuadra(client) == total_antes


def test_cp05_la_coautoria_no_infla_el_total(base_consolidada):
    """CP-05 · «A» es de Ana y Luis: cuenta una sola vez en el total, aunque sume para los dos en
    las métricas por profesor. El total cuenta obras, no autorías."""
    client = TestClient(app)
    total = _assert_total_cuadra(client)

    profesores = {p["full_name"]: p for p in client.get("/api/v1/metrics/professors").json()["items"]}
    suma_por_profesor = sum(p["products"] for p in profesores.values())
    # La obra coautorada se contabiliza para los dos profesores, así que la suma por profesor es
    # mayor que el total de obras: justamente por eso el total no puede salir de ahí.
    assert suma_por_profesor > total
    assert profesores["Ana Morales"]["products"] + profesores["Luis Paredes"]["products"] == suma_por_profesor


def test_cp06_la_invariante_se_mantiene_bajo_filtros(base_consolidada, profesor, consejo):
    """CP-06 · El total sigue cuadrando con el timeline al filtrar por periodo, y un registro nuevo
    verificado fuera del periodo no altera el total filtrado."""
    client = TestClient(app)
    # Periodo 2023-2024: 4 de las 5 obras consolidadas (A, B, C, D).
    total_periodo = _assert_total_cuadra(client, year_from=2023, year_to=2024)
    assert total_periodo == 4

    # Un registro nuevo verificado en 2026 no entra en el periodo 2023-2024...
    product_id = _registrar(profesor, year=2026)
    _decidir(_sesion(CONSEJERO), product_id, "verificado")
    assert _assert_total_cuadra(client, year_from=2023, year_to=2024) == total_periodo
    # ...pero sí sube el total sin filtro, y la invariante se mantiene en ambos.
    assert _assert_total_cuadra(client) == base_consolidada["verificadas"] + 1
