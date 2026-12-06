"""
T-HU05-06 (PGPCECMC-52) - Pruebas funcionales, de acceso público y de rendimiento de HU05
"Visualizar la producción científica". Criterios: CA13, CA14 y CA15.
Responsable: Camilo Vásquez (tester).

Esta tarea reúne:
  - Acceso público (CA13, CA14): PR-HU05-01 (PGPCECMC-107), tests/acceptance/test_pr_hu05_01.py
    y frontend/src/pages/PublicCatalogPage.pr-hu05-01.test.jsx.
  - Rendimiento (CA15, RNF02, RNF05): PR-HU05-02 (PGPCECMC-108),
    tests/performance/test_pr_hu05_02_carga.py (visitantes simultáneos), junto con
    tests/performance/test_t_hu05_04_tiempos.py de T-HU05-04 (doble de registros).
Aquí se agregan las pruebas funcionales de la paginación (CA15): que recorrer el listado no
pierda ni repita productos, cómo responde en los bordes y con el catálogo vacío. El mensaje de
«no hay productos» en la pantalla está en frontend/src/pages/PublicCatalogPage.test.jsx (T-HU05-05).

Ruta probada: GET /api/v1/products/catalog. La base de datos es la SQLite en memoria de
tests/conftest.py; los productos se insertan directo porque solo se prueba la lectura pública.
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.product import Product
from app.models.user import User
from tests.support.directorio_ldap import PROFESOR, instalar_directorio

CATALOG_URL = "/api/v1/products/catalog"
PRODUCTS_URL = "/api/v1/products"
TAMANO_PAGINA = 10
MISMA_FECHA = datetime(2026, 11, 26, 4, 7)  # como una carga masiva, que registra todo a la vez


def _sembrar(db, cantidad: int, estado: str = "verificado") -> set[str]:
    """`cantidad` productos con solo dos años y la misma fecha de registro: el peor caso de
    empates para el orden (año, fecha de registro, id) del listado."""
    autor = db.query(User).filter_by(username="autor_catalogo").one_or_none()
    if autor is None:
        autor = User(username="autor_catalogo", email="autor_catalogo@yachaytech.edu.ec", full_name="Autor", role="professor")
        db.add(autor)
        db.flush()
    productos = [
        Product(
            owner_id=autor.id,
            school="ECMC",
            type="publicacion",
            title=f"Obra {estado} {i}",
            authors=["María García"],
            year=2025 if i % 2 else 2024,
            research_line="Computación científica",
            status=estado,
            source="orcid",
            created_at=MISMA_FECHA,
        )
        for i in range(cantidad)
    ]
    db.add_all(productos)
    db.commit()
    return {producto.id for producto in productos}


def _pagina(numero: int, tamano: int = TAMANO_PAGINA) -> dict:
    respuesta = TestClient(app).get(CATALOG_URL, params={"limit": tamano, "offset": (numero - 1) * tamano})
    assert respuesta.status_code == 200
    return respuesta.json()


def test_cp01_recorrer_todas_las_paginas_no_pierde_ni_repite_productos(db_session):
    """CP-01 · CA15: con 57 productos que comparten año y fecha de registro, recorrer las 6
    páginas entrega cada producto exactamente una vez, del año más reciente al más antiguo."""
    esperados = _sembrar(db_session, 57)

    vistos = []
    for numero in range(1, 7):
        vistos += _pagina(numero)["items"]

    ids = [item["id"] for item in vistos]
    assert len(ids) == len(set(ids)) == 57
    assert set(ids) == esperados
    anios = [item["year"] for item in vistos]
    assert anios == sorted(anios, reverse=True)


def test_cp02_la_ultima_pagina_puede_venir_incompleta_y_mas_alla_llega_vacia(db_session):
    """CP-02 · CA15: con 57 productos la página 6 trae 7, y pedir la página 7 no es un error:
    llega vacía con el total correcto."""
    _sembrar(db_session, 57)

    ultima, siguiente = _pagina(6), _pagina(7)

    assert ultima["total"] == siguiente["total"] == 57
    assert len(ultima["items"]) == 7
    assert siguiente["items"] == []


@pytest.mark.parametrize(
    "params, codigo",
    [
        ({"limit": 100}, 200),
        ({"limit": 1}, 200),
        ({"limit": 0}, 422),
        ({"limit": 101}, 422),
        ({"offset": -1}, 422),
        ({"limit": "diez"}, 422),
    ],
    ids=["maximo-100", "minimo-1", "cero", "mas-de-100", "offset-negativo", "no-numerico"],
)
def test_cp03_el_tamano_de_pagina_tiene_limites(db_session, params, codigo):
    """CP-03 · CA15: el tamaño de página va de 1 a 100; fuera de ese rango, o con un
    desplazamiento negativo, la consulta se rechaza con 422 en vez de devolver la tabla entera."""
    _sembrar(db_session, 120)

    respuesta = TestClient(app).get(CATALOG_URL, params=params)

    assert respuesta.status_code == codigo
    if codigo == 200:
        assert len(respuesta.json()["items"]) == params["limit"]


def test_cp04_sin_productos_publicados_el_listado_llega_vacio_sin_error(db_session):
    """CP-04 · CA15: si solo hay productos pendientes o rechazados, el catálogo responde 200
    con total 0 y sin elementos; es lo que la pantalla usa para mostrar «Todavía no hay
    productos publicados»."""
    _sembrar(db_session, 5, estado="cargado")
    _sembrar(db_session, 5, estado="rechazado")

    assert _pagina(1) == {"total": 0, "items": []}


def test_cp05_el_total_solo_cambia_con_lo_que_aprueba_el_consejo(monkeypatch, db_session):
    """CP-05 · CA13 y CA15: el total del listado no cuenta lo que el profesor acaba de cargar;
    sube cuando el consejo aprueba y no cambia cuando rechaza."""
    instalar_directorio(monkeypatch)
    profesor = TestClient(app)
    assert profesor.post("/api/v1/auth/login", json={"username": PROFESOR["uid"], "password": PROFESOR["password"]}).status_code == 200
    consejero = User(username="consejo1", email="consejo1@yachaytech.edu.ec", full_name="Consejo ECMC", role="reviewer")
    db_session.add(consejero)
    db_session.commit()
    consejo = TestClient(app)
    consejo.cookies.set("access_token", create_access_token({"sub": "consejo1", "user_id": consejero.id, "role": "reviewer"}))
    publicacion = {
        "type": "publicacion", "authors": ["María García"], "year": 2025, "research_line": "Ciencia de datos",
    }
    aprobada = profesor.post(PRODUCTS_URL, json={**publicacion, "title": "Aprobada", "doi": "10.5555/a.1"}).json()["id"]
    rechazada = profesor.post(PRODUCTS_URL, json={**publicacion, "title": "Rechazada", "doi": "10.5555/r.1"}).json()["id"]
    assert _pagina(1)["total"] == 0

    assert consejo.patch(f"{PRODUCTS_URL}/{aprobada}/review", json={"decision": "verificado"}).status_code == 200
    rechazo = {"decision": "rechazado", "reason": "Fuera de alcance."}
    assert consejo.patch(f"{PRODUCTS_URL}/{rechazada}/review", json=rechazo).status_code == 200

    assert _pagina(1)["total"] == 1
    assert [item["id"] for item in _pagina(1)["items"]] == [aprobada]
