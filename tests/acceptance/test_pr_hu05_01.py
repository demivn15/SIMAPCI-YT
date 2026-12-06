"""
PR-HU05-01 (PGPCECMC-107) - Prueba de aceptación de HU05 "Visualizar la producción científica".
Acceso sin sesión al listado y al detalle de un producto.
Criterios: CA13 y CA14 (y las reglas RV-01 a RV-03 de T-HU05-02).
Responsable: Camilo Vásquez (tester). Parte de T-HU05-06 (PGPCECMC-52).

Procedimiento (Jira): acceder sin sesión al listado y abrir el detalle de un producto.
Resultado esperado (Jira): el listado y el detalle se muestran sin autenticación y sin datos
privados.

Rutas probadas: GET /api/v1/products/catalog y GET /api/v1/products/catalog/{id}. La parte de la
pantalla (/produccion y /produccion/:id) está en
frontend/src/pages/PublicCatalogPage.pr-hu05-01.test.jsx.

Reglas (T-HU05-02, PGPCECMC-48, «Reglas y definiciones del Sprint 2», sección 3):
- RV-01: el catálogo y el detalle públicos solo muestran productos «verificado».
- RV-02: «cargado» y «rechazado» solo los ven su dueño y el Revisor; cualquier otro, igual que
  un visitante.
- RV-03: lo importado desde ORCID se identifica como tal.
- Campos públicos del detalle (CA14): no se exponen correo, usuario, ids internos de cuentas,
  motivo de rechazo ni autor de la decisión.

Servicios simulados: directorio LDAP (sesión real del profesor). La base de datos
es la SQLite en memoria de tests/conftest.py.
"""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.user import User
from tests.support.directorio_ldap import PROFESOR, instalar_directorio

LOGIN_URL = "/api/v1/auth/login"
PRODUCTS_URL = "/api/v1/products"
CATALOG_URL = "/api/v1/products/catalog"
MOTIVO_RECHAZO = "El DOI declarado pertenece a otra revista."

PUBLICACION = {
    "type": "publicacion",
    "title": "Métodos espectrales para ecuaciones de reacción-difusión",
    "authors": ["María García", "Juan Pérez"],
    "year": 2024,
    "research_line": "Computación científica",
    "doi": "10.1016/j.jcp.2024.112345",
    "venue": "Journal of Computational Physics",
    "abstract": "Se comparan esquemas espectrales para problemas de reacción-difusión.",
}
PROYECTO = {
    "type": "proyecto",
    "title": "Modelos de optimización para redes eléctricas",
    "authors": ["María García"],
    "year": 2025,
    "research_line": "Ecuaciones diferenciales, análisis matemático, modelamiento y optimización",
    "project_code": "ECMC-2025-07",
    "project_status": "activo",
}
RECHAZADA = {**PUBLICACION, "title": "Publicación rechazada por el consejo", "doi": "10.5555/rechazada.1"}
PENDIENTE = {**PUBLICACION, "title": "Publicación que espera revisión", "doi": "10.5555/pendiente.1"}
OBRA_ORCID = {
    "external_id": "put-code-5001",
    "title": "Redes neuronales para series de tiempo climáticas",
    "authors": ["María García"],
    "year": 2023,
    "research_line": "Inteligencia artificial",
    "doi": "10.1007/s00521-023-55555-1",
    "venue": "Neural Computing and Applications",
}

# Lo que nunca debe salir en la vista pública (CA14 y tabla 3.3 de T-HU05-02)
CLAVES_PRIVADAS = {"owner_id", "owner", "reviewed_by", "reviewed_at", "review_reason", "external_id", "email", "username"}


def _sesion(usuario: dict) -> TestClient:
    cliente = TestClient(app)
    respuesta = cliente.post(LOGIN_URL, json={"username": usuario["uid"], "password": usuario["password"]})
    assert respuesta.status_code == 200
    return cliente


@pytest.fixture
def produccion(monkeypatch, db_session) -> dict:
    """Producción de la Escuela con productos en los tres estados y una obra de ORCID.

    El profesor registra por la API, el consejo aprueba o rechaza por la API e importa desde
    ORCID: el mismo camino que en producción. Devuelve los ids por nombre.
    """
    instalar_directorio(monkeypatch)
    profesor = _sesion(PROFESOR)
    consejero = User(username="consejo1", email="consejo1@yachaytech.edu.ec", full_name="Consejo ECMC", role="reviewer")
    db_session.add(consejero)
    db_session.commit()
    consejo = TestClient(app)
    consejo.cookies.set(
        "access_token", create_access_token({"sub": consejero.username, "user_id": consejero.id, "role": "reviewer"})
    )

    ids = {}
    for nombre, datos in [("publicacion", PUBLICACION), ("proyecto", PROYECTO), ("rechazada", RECHAZADA), ("pendiente", PENDIENTE)]:
        respuesta = profesor.post(PRODUCTS_URL, json=datos)
        assert respuesta.status_code == 201
        ids[nombre] = respuesta.json()["id"]
    for nombre in ("publicacion", "proyecto"):
        assert consejo.patch(f"{PRODUCTS_URL}/{ids[nombre]}/review", json={"decision": "verificado"}).status_code == 200
    rechazo = {"decision": "rechazado", "reason": MOTIVO_RECHAZO}
    assert consejo.patch(f"{PRODUCTS_URL}/{ids['rechazada']}/review", json=rechazo).status_code == 200
    importada = profesor.post(f"{PRODUCTS_URL}/orcid-import", json=[OBRA_ORCID])
    assert importada.status_code == 200
    ids["orcid"] = importada.json()[0]["id"]
    return ids


def _listado(cliente: TestClient) -> dict:
    respuesta = cliente.get(CATALOG_URL, params={"limit": 100})
    assert respuesta.status_code == 200
    return respuesta.json()


def test_cp01_un_visitante_sin_sesion_ve_el_listado_de_lo_verificado(produccion):
    """CP-01 · CA13 y RV-01: sin sesión, el listado responde 200 con los productos verificados
    (la publicación y el proyecto aprobados y la obra de ORCID); lo pendiente y lo rechazado no."""
    listado = _listado(TestClient(app))

    assert listado["total"] == 3
    assert {item["id"] for item in listado["items"]} == {produccion["publicacion"], produccion["proyecto"], produccion["orcid"]}
    assert {item["status"] for item in listado["items"]} == {"verificado"}


@pytest.mark.parametrize("quien", ["cookie inválida", "token vencido", "estudiante", "profesor dueño"])
def test_cp02_el_listado_publico_no_depende_de_la_sesion(produccion, monkeypatch, quien):
    """CP-02 · CA13 y RV-02: con una cookie inválida o vencida, con sesión de estudiante o de
    profesor, el listado público responde 200 con exactamente lo mismo que ve un visitante."""
    cliente = TestClient(app)
    if quien == "cookie inválida":
        cliente.cookies.set("access_token", "no-es-un-token")
    elif quien == "token vencido":
        cliente.cookies.set("access_token", create_access_token({"sub": "mgarcia", "role": "professor"}, timedelta(minutes=-5)))
    elif quien == "estudiante":
        # El login solo admite profesores, así que la cuenta de otro rol se simula con su token.
        cliente.cookies.set("access_token", create_access_token({"sub": "lestudiante", "role": "student"}))
    else:
        cliente = _sesion(PROFESOR)

    assert _listado(cliente) == _listado(TestClient(app))


def test_cp03_el_detalle_de_una_publicacion_muestra_sus_datos_publicos(produccion):
    """CP-03 · CA14: sin sesión, el detalle de una publicación trae título, autores, tipo, año,
    identificador (DOI), revista y resumen."""
    respuesta = TestClient(app).get(f"{CATALOG_URL}/{produccion['publicacion']}")

    assert respuesta.status_code == 200
    detalle = respuesta.json()
    assert detalle["title"] == PUBLICACION["title"]
    assert detalle["authors"] == PUBLICACION["authors"]
    assert detalle["type"] == "publicacion"
    assert detalle["year"] == PUBLICACION["year"]
    assert detalle["doi"] == PUBLICACION["doi"]
    assert detalle["venue"] == PUBLICACION["venue"]
    assert detalle["abstract"] == PUBLICACION["abstract"]


def test_cp04_el_detalle_de_un_proyecto_usa_su_codigo_como_identificador(produccion):
    """CP-04 · CA14: el detalle de un proyecto trae su código institucional y su estado."""
    detalle = TestClient(app).get(f"{CATALOG_URL}/{produccion['proyecto']}").json()

    assert detalle["type"] == "proyecto"
    assert detalle["project_code"] == PROYECTO["project_code"]
    assert detalle["project_status"] == "activo"
    assert detalle["doi"] is None


def test_cp05_ni_el_listado_ni_el_detalle_exponen_datos_privados(produccion):
    """CP-05 · CA14: ninguna respuesta pública lleva el dueño, quién revisó ni cuándo, el motivo
    de una decisión ni identificadores externos; tampoco aparecen el correo ni el usuario del
    profesor o del consejero en ninguna parte del texto."""
    visitante = TestClient(app)
    respuestas = [visitante.get(CATALOG_URL, params={"limit": 100})]
    respuestas += [visitante.get(f"{CATALOG_URL}/{produccion[nombre]}") for nombre in ("publicacion", "proyecto", "orcid")]

    for respuesta in respuestas:
        assert respuesta.status_code == 200
        cuerpo = respuesta.json()
        for item in cuerpo.get("items", [cuerpo]):
            assert not CLAVES_PRIVADAS & item.keys()
        for privado in (PROFESOR["mail"], PROFESOR["uid"], "consejo1", MOTIVO_RECHAZO):
            assert privado not in respuesta.text


@pytest.mark.parametrize("estado", ["pendiente", "rechazada"])
def test_cp06_un_producto_no_publicado_no_se_lee_aunque_se_conozca_su_id(produccion, estado):
    """CP-06 · RV-01 y RV-02: un producto pendiente o rechazado responde 404 a un visitante,
    igual que un id inexistente, aunque se conozca su id."""
    visitante = TestClient(app)

    respuesta = visitante.get(f"{CATALOG_URL}/{produccion[estado]}")

    assert respuesta.status_code == 404
    assert respuesta.json() == visitante.get(f"{CATALOG_URL}/no-existe").json()


def test_cp07_la_obra_importada_de_orcid_se_identifica_como_tal(produccion):
    """CP-07 · RV-03: la obra que llegó desde ORCID se marca con su origen; lo registrado por el
    profesor y aprobado, como manual."""
    visitante = TestClient(app)

    assert visitante.get(f"{CATALOG_URL}/{produccion['orcid']}").json()["source"] == "orcid"
    assert visitante.get(f"{CATALOG_URL}/{produccion['publicacion']}").json()["source"] == "manual"


def test_cp08_cada_elemento_del_listado_abre_su_detalle_con_los_mismos_datos(produccion):
    """CP-08 · CA13 y CA14: cada producto del listado se abre por su id y el detalle trae los
    mismos datos que el listado."""
    visitante = TestClient(app)

    for item in _listado(visitante)["items"]:
        assert visitante.get(f"{CATALOG_URL}/{item['id']}").json() == item
