"""
PR-HU06-01 (PGPCECMC-109) - Prueba de aceptación de HU06 "Filtrar la producción científica".
Combinación de filtros de tipo, profesor y periodo.
Criterios: CA16 y CA17 (y las reglas F-01 a F-05 y RFL-01, RFL-02 y RFL-04 de T-HU06-02).
Responsable: Camilo Vásquez (tester). Parte de T-HU06-06 (PGPCECMC-58).

Procedimiento (Jira): combinar filtros de tipo, profesor y periodo, y probar una combinación sin
coincidencias.
Resultado esperado (Jira): los resultados cumplen todos los filtros y el caso vacío se informa
correctamente.

Rutas probadas: GET /api/v1/products/catalog (con type, owner_id, year_from, year_to,
research_line y q) y GET /api/v1/products/catalog/professors, que da las opciones de profesor. La
parte de la pantalla está en frontend/src/pages/PublicCatalogPage.pr-hu06-01.test.jsx.

Reglas (T-HU06-02, PGPCECMC-54, «Reglas y definiciones del Sprint 2», sección 4): F-01 tipo,
F-02 profesor, F-03 periodo por rango de años; F-04 línea y F-05 texto. RFL-01: los filtros se
combinan con «y»; RFL-02: sin coincidencias se informa; RFL-04: orden por año descendente.

La base de datos es la SQLite en memoria de tests/conftest.py; los productos se insertan directo
porque solo se prueba la consulta pública.
"""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User

CATALOG_URL = "/api/v1/products/catalog"
PROFESSORS_URL = "/api/v1/products/catalog/professors"
LINEAS = ("Ciencia de datos", "Computación científica", "Inteligencia artificial")
PROFESORES = ("Ana Torres", "Luis Paz", "María García")


@pytest.fixture
def catalogo(db_session) -> list[Product]:
    """Producción de tres profesores con publicaciones y proyectos entre 2015 y 2025.

    Ana Torres solo tiene publicaciones (para la combinación sin coincidencias). Además hay
    productos pendientes y rechazados que cumplen los mismos filtros y nunca deben aparecer.
    """
    autores = [
        User(username=f"prof{i}", email=f"prof{i}@yachaytech.edu.ec", full_name=nombre, role="professor")
        for i, nombre in enumerate(PROFESORES)
    ]
    db_session.add_all(autores)
    db_session.flush()
    productos = []
    for i in range(66):
        autor = autores[i % 3]
        es_proyecto = autor.full_name != "Ana Torres" and i % 2 == 0
        productos.append(Product(
            owner_id=autor.id,
            school="ECMC",
            type="proyecto" if es_proyecto else "publicacion",
            title=f"{'Proyecto' if es_proyecto else 'Artículo'} sobre redes {i}",
            authors=[autor.full_name],
            year=2015 + i % 11,
            research_line=LINEAS[(i // 3) % 3],
            doi=None if es_proyecto else f"10.5555/hu06.{i}",
            project_code=f"ECMC-HU06-{i}" if es_proyecto else None,
            project_status="activo" if es_proyecto else None,
            status={0: "cargado", 3: "rechazado"}.get(i % 7, "verificado"),
            source="manual",
            created_at=datetime(2024, 1, 1) + timedelta(minutes=i),
        ))
    db_session.add_all(productos)
    db_session.commit()
    return productos


def _profesor(nombre: str) -> str:
    """Id del profesor tal como lo obtiene la pantalla: de las opciones públicas."""
    opciones = TestClient(app).get(PROFESSORS_URL).json()
    return next(opcion["id"] for opcion in opciones if opcion["full_name"] == nombre)


def _consultar(**filtros) -> dict:
    respuesta = TestClient(app).get(CATALOG_URL, params={"limit": 100, **filtros})
    assert respuesta.status_code == 200
    return respuesta.json()


def _esperados(catalogo, **condiciones) -> set[str]:
    """Los ids que deberían salir: verificados y que cumplen TODAS las condiciones."""
    return {
        p.id for p in catalogo
        if p.status == "verificado" and all(condicion(p) for condicion in condiciones.values())
    }


@pytest.mark.parametrize("filtro", ["tipo", "profesor", "periodo"])
def test_cp01_cada_filtro_por_separado_devuelve_solo_lo_que_lo_cumple(catalogo, filtro):
    """CP-01 · CA16 (F-01, F-02 y F-03): cada filtro por separado devuelve exactamente los
    productos verificados que lo cumplen."""
    if filtro == "tipo":
        resultado, esperados = _consultar(type="proyecto"), _esperados(catalogo, t=lambda p: p.type == "proyecto")
    elif filtro == "profesor":
        dueno = _profesor("Luis Paz")
        resultado, esperados = _consultar(owner_id=dueno), _esperados(catalogo, o=lambda p: p.owner_id == dueno)
    else:
        resultado = _consultar(year_from=2018, year_to=2021)
        esperados = _esperados(catalogo, y=lambda p: 2018 <= p.year <= 2021)

    assert esperados
    assert {item["id"] for item in resultado["items"]} == esperados
    assert resultado["total"] == len(esperados)


def test_cp02_tipo_profesor_y_periodo_combinados_cumplen_los_tres_a_la_vez(catalogo):
    """CP-02 · CA16 y RFL-01: con tipo, profesor y periodo a la vez, cada resultado cumple los
    tres filtros y no falta ninguno de los que los cumplen."""
    dueno = _profesor("María García")

    resultado = _consultar(type="proyecto", owner_id=dueno, year_from=2016, year_to=2022)

    esperados = _esperados(
        catalogo,
        t=lambda p: p.type == "proyecto",
        o=lambda p: p.owner_id == dueno,
        y=lambda p: 2016 <= p.year <= 2022,
    )
    assert esperados
    assert {item["id"] for item in resultado["items"]} == esperados
    for item in resultado["items"]:
        assert item["type"] == "proyecto" and 2016 <= item["year"] <= 2022
        assert item["authors"] == ["María García"]


def test_cp03_los_cinco_filtros_tambien_se_combinan(catalogo):
    """CP-03 · CA16 (F-04 y F-05): la línea de investigación y la búsqueda de texto se suman a
    los tres filtros principales con la misma regla «y»."""
    dueno = _profesor("Luis Paz")

    resultado = _consultar(
        type="publicacion", owner_id=dueno, year_from=2015, year_to=2025,
        research_line="Inteligencia artificial", q="ARTICULO SOBRE REDES",
    )

    esperados = _esperados(
        catalogo,
        t=lambda p: p.type == "publicacion",
        o=lambda p: p.owner_id == dueno,
        l=lambda p: p.research_line == "Inteligencia artificial",
    )
    assert esperados
    assert {item["id"] for item in resultado["items"]} == esperados


def test_cp04_el_periodo_incluye_los_dos_extremos(catalogo):
    """CP-04 · CA16 (F-03): «desde» y «hasta» son inclusivos: el periodo 2020-2020 trae solo
    los productos de 2020 y el 2024-2025 incluye los de 2024 y 2025."""
    solo_2020 = _consultar(year_from=2020, year_to=2020)
    ultimos = _consultar(year_from=2024, year_to=2025)

    assert {item["year"] for item in solo_2020["items"]} == {2020}
    assert {item["year"] for item in ultimos["items"]} == {2024, 2025}
    assert solo_2020["total"] == len(_esperados(catalogo, y=lambda p: p.year == 2020))


def test_cp05_una_combinacion_sin_coincidencias_se_informa_vacia(catalogo):
    """CP-05 · CA17 y RFL-02: Ana Torres no tiene proyectos, así que «proyecto» + «Ana Torres»
    responde 200 con total 0 y sin productos (ni pendientes, ni de otros profesores)."""
    resultado = _consultar(type="proyecto", owner_id=_profesor("Ana Torres"))

    assert resultado == {"total": 0, "items": []}


def test_cp06_lo_no_publicado_no_aparece_aunque_cumpla_los_filtros(catalogo):
    """CP-06 · CA17: los productos pendientes o rechazados que cumplen el filtro no se cuentan
    ni se muestran (no son «productos pertinentes» del catálogo)."""
    no_publicados = {p.id for p in catalogo if p.status != "verificado" and p.type == "proyecto"}

    resultado = _consultar(type="proyecto")

    assert no_publicados
    assert not no_publicados & {item["id"] for item in resultado["items"]}
    assert {item["status"] for item in resultado["items"]} == {"verificado"}


def test_cp07_los_filtros_se_aplican_antes_de_paginar_y_en_orden(catalogo):
    """CP-07 · CA16 y RFL-04: con filtros, recorrer las páginas de 5 entrega cada resultado una
    sola vez, el total no cambia entre páginas y el orden es del año más reciente al más antiguo."""
    filtros = {"type": "publicacion", "year_from": 2015, "year_to": 2025}
    esperados = _esperados(catalogo, t=lambda p: p.type == "publicacion")

    vistos, totales = [], set()
    for pagina in range(0, len(esperados) + 5, 5):
        cuerpo = TestClient(app).get(CATALOG_URL, params={**filtros, "limit": 5, "offset": pagina}).json()
        vistos += cuerpo["items"]
        totales.add(cuerpo["total"])

    assert totales == {len(esperados)}
    assert [item["id"] for item in vistos] and len(vistos) == len({item["id"] for item in vistos})
    assert {item["id"] for item in vistos} == esperados
    anios = [item["year"] for item in vistos]
    assert anios == sorted(anios, reverse=True)


def test_cp08_las_opciones_de_profesor_son_publicas_y_sin_datos_privados(catalogo):
    """CP-08 · CA16 (F-02): las opciones del filtro de profesor se consultan sin sesión, solo
    traen el id y el nombre de quienes tienen producción publicada, y no exponen correo ni usuario."""
    respuesta = TestClient(app).get(PROFESSORS_URL)

    assert respuesta.status_code == 200
    assert {opcion["full_name"] for opcion in respuesta.json()} == set(PROFESORES)
    assert all(set(opcion) == {"id", "full_name"} for opcion in respuesta.json())
    assert "@yachaytech.edu.ec" not in respuesta.text and "prof0" not in respuesta.text


def test_cp09_el_periodo_ofrece_los_anios_de_toda_la_produccion_publicada(catalogo, db_session):
    """CP-09 · CA16 (F-03), D-17 corregido: GET /catalog/years da el primer y el último año de la
    producción publicada, para que el selector de periodo la abarque entera; los años de
    productos pendientes o rechazados no cuentan."""
    db_session.add(Product(
        owner_id=catalogo[0].owner_id, school="ECMC", type="publicacion", title="Pendiente antigua",
        authors=["Ana Torres"], year=1990, research_line=LINEAS[0], status="cargado", source="manual",
    ))
    # D-17 era justo esto: obras publicadas antes de 2011 (la base consolidada llega a 1987) que el
    # periodo no ofrecía. Una obra verificada de 1987 debe abrir el rango.
    db_session.add(Product(
        owner_id=catalogo[0].owner_id, school="ECMC", type="publicacion", title="Trayectoria anterior",
        authors=["Ana Torres"], year=1987, research_line=LINEAS[0], status="verificado", source="manual",
    ))
    db_session.commit()
    publicados = [p.year for p in catalogo if p.status == "verificado"] + [1987]

    respuesta = TestClient(app).get(f"{CATALOG_URL}/years")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"year_min": min(publicados), "year_max": max(publicados)}


def test_cp10_sin_produccion_publicada_el_rango_de_anios_viene_vacio(db_session):
    """CP-10 · CA17: con el catálogo vacío, el rango de años responde 200 con ambos valores
    vacíos (la pantalla usa entonces sus años por defecto)."""
    assert TestClient(app).get(f"{CATALOG_URL}/years").json() == {"year_min": None, "year_max": None}


@pytest.mark.parametrize(
    "filtros",
    [{"type": "libro"}, {"year_from": "dos mil"}, {"year_to": 0}, {"q": "x" * 121}],
    ids=["tipo-inexistente", "anio-no-numerico", "anio-cero", "texto-demasiado-largo"],
)
def test_cp11_un_filtro_mal_formado_se_rechaza_en_vez_de_ignorarse(catalogo, filtros):
    """CP-11 · CA17: un filtro con un valor imposible responde 422; no se ignora en silencio
    (eso mostraría productos que no cumplen lo que el usuario pidió)."""
    assert TestClient(app).get(CATALOG_URL, params=filtros).status_code == 422
