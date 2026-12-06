"""
PR-HU06-02 (PGPCECMC-110) - Prueba de rendimiento de HU06 "Filtrar la producción científica".
Rendimiento de los filtros bajo concurrencia.
Criterio: CA18, con RNF02 (rendimiento).
Responsable: Camilo Vásquez (tester). Parte de T-HU06-06 (PGPCECMC-58).

Procedimiento (Jira): ejecutar filtros bajo el escenario de concurrencia de RNF02.
Resultado esperado (Jira): se cumple el umbral de respuesta y no ocurren errores críticos.

Qué mide: visitantes SIMULTÁNEOS que aplican, cambian y combinan filtros en el listado público
(GET /api/v1/products/catalog) sobre un catálogo del tamaño de la producción real de la ECMC
(1000 productos verificados de 20 profesores, más pendientes y rechazados). Cada visitante recorre
las combinaciones de CA18: tipo, profesor, periodo, línea, texto y sus mezclas. Además del tiempo
se comprueba que, bajo carga, cada respuesta siga cumpliendo los filtros pedidos.

Base de datos: un archivo SQLite temporal creado desde el modelo, con los índices de T-HU06-04
(ix_products_catalog_type, _owner y _line), porque la base en memoria de tests/conftest.py no
admite peticiones simultáneas. NO incluye la latencia de red de MySQL; esa parte se mide en el
entorno de despliegue.

Valores PROVISIONALES mientras el equipo confirma RNF02 (no está escrito en Jira ni en el repo):
p95 <= 500 ms (RNF02_P95_MS) con 10 visitantes simultáneos (RNF02_USUARIOS), cada uno con
RNF02_CONSULTAS_POR_USUARIO consultas. Ejecutar con -s para ver la tabla:

    pytest tests/performance/test_pr_hu06_02_filtros_concurrencia.py -s
"""

import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.product import Product
from app.models.user import User

CATALOG_URL = "/api/v1/products/catalog"

UMBRAL_P95_MS = float(os.environ.get("RNF02_P95_MS", "500"))
USUARIOS_BASE = int(os.environ.get("RNF02_USUARIOS", "10"))
CONSULTAS_POR_USUARIO = int(os.environ.get("RNF02_CONSULTAS_POR_USUARIO", "12"))
PRODUCTOS_VERIFICADOS = 1000
PROFESORES = 20
LINEAS = ("Ciencia de datos", "Computación científica", "Inteligencia artificial", "Tecnologías de la información")

RESULTADOS: dict[str, dict[str, float]] = {}


@pytest.fixture
def catalogo_real(tmp_path, monkeypatch) -> list[dict]:
    """Catálogo en un archivo SQLite; devuelve las combinaciones de filtros a ejecutar."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'filtros.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Sesion = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with Sesion() as db:
        autores = [
            User(username=f"prof{i}", email=f"prof{i}@yachaytech.edu.ec", full_name=f"Profesor {i:02d}", role="professor")
            for i in range(PROFESORES)
        ]
        db.add_all(autores)
        db.flush()
        estados = ["verificado"] * PRODUCTOS_VERIFICADOS + ["cargado", "rechazado"] * 50
        db.add_all([
            Product(
                owner_id=autores[i % PROFESORES].id,
                school="ECMC",
                type="proyecto" if i % 5 == 0 else "publicacion",
                title=f"Obra {i} sobre {'redes neuronales' if i % 3 == 0 else 'ecuaciones diferenciales'}",
                authors=[autores[i % PROFESORES].full_name],
                year=1995 + i % 31,
                research_line=LINEAS[(i // 7) % 4],
                project_code=f"ECMC-F-{i}" if i % 5 == 0 else None,
                project_status="activo" if i % 5 == 0 else None,
                status=estado,
                source="orcid" if i % 2 else "manual",
                created_at=datetime(2024, 1, 1) + timedelta(minutes=i),
            )
            for i, estado in enumerate(estados)
        ])
        db.commit()
        uno, otro = autores[3].id, autores[11].id

    def db_del_catalogo():
        with Sesion() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, db_del_catalogo)
    yield [
        {"type": "proyecto"},
        {"owner_id": uno},
        {"year_from": 2010, "year_to": 2020},
        {"research_line": "Inteligencia artificial"},
        {"q": "neuronales"},
        {"type": "publicacion", "owner_id": otro},
        {"type": "proyecto", "year_from": 2000, "year_to": 2015},
        {"owner_id": uno, "research_line": "Ciencia de datos", "year_from": 1995},
        {"type": "publicacion", "q": "ECUACIONES", "year_to": 2005},
        {"type": "proyecto", "owner_id": otro, "year_from": 2024, "year_to": 2024},
        {},  # el usuario limpia los filtros (CA18)
    ]
    engine.dispose()


def _cumple(item: dict, filtros: dict) -> bool:
    return (
        item.get("status") == "verificado"
        and (not filtros.get("type") or item["type"] == filtros["type"])
        and (not filtros.get("year_from") or item["year"] >= filtros["year_from"])
        and (not filtros.get("year_to") or item["year"] <= filtros["year_to"])
        and (not filtros.get("research_line") or item["research_line"] == filtros["research_line"])
        and (not filtros.get("q") or filtros["q"].lower() in item["title"].lower())
    )


def _visitante(numero: int, combinaciones: list[dict]) -> list[tuple[float, int, bool]]:
    """Un visitante aplica, cambia y limpia filtros: CONSULTAS_POR_USUARIO consultas seguidas."""
    cliente = TestClient(app, raise_server_exceptions=False)
    resultados = []
    for paso in range(CONSULTAS_POR_USUARIO):
        filtros = combinaciones[(numero + paso) % len(combinaciones)]
        inicio = time.perf_counter()
        respuesta = cliente.get(CATALOG_URL, params={"limit": 10, "offset": 0, **filtros})
        ms = (time.perf_counter() - inicio) * 1000
        correcto = respuesta.status_code == 200 and all(_cumple(item, filtros) for item in respuesta.json()["items"])
        resultados.append((ms, respuesta.status_code, correcto))
    return resultados


def test_cp01_los_filtros_cumplen_el_umbral_con_visitantes_simultaneos(catalogo_real):
    """CP-01 · CA18 y RNF02: con visitantes simultáneos que combinan y cambian filtros, todas las
    respuestas son 200, todas cumplen los filtros pedidos y el p95 queda dentro del umbral."""
    _visitante(0, catalogo_real)  # calentamiento
    usuarios = USUARIOS_BASE

    with ThreadPoolExecutor(max_workers=usuarios) as pool:
        resultados = [r for lista in pool.map(lambda n: _visitante(n, catalogo_real), range(usuarios)) for r in lista]

    tiempos = sorted(ms for ms, _, _ in resultados)
    p95 = tiempos[int(0.95 * (len(tiempos) - 1))]
    RESULTADOS["filtros combinados"] = {
        "usuarios": usuarios, "n": len(tiempos), "p50": statistics.median(tiempos), "p95": p95, "max": tiempos[-1],
    }
    assert len(resultados) == usuarios * CONSULTAS_POR_USUARIO
    assert {codigo for _, codigo, _ in resultados} == {200}, "hubo errores al responder"
    assert all(correcto for _, _, correcto in resultados), "alguna respuesta no cumplía sus filtros"
    assert p95 <= UMBRAL_P95_MS, f"filtros combinados: p95={p95:.1f} ms"


def test_cp02_la_busqueda_de_texto_cumple_el_umbral_aunque_no_use_indice(catalogo_real):
    """CP-02 · CA18 (F-05): la búsqueda de texto es el único filtro que no puede usar un índice
    (LIKE sobre título, autores, DOI, revista y código). Una consulta de texto, sola, cumple el
    umbral; la tabla muestra cuánto más tarda que un filtro con índice."""
    cliente = TestClient(app)
    medidas = {}
    for nombre, filtros in {"solo texto": {"q": "neuronales"}, "solo tipo (con índice)": {"type": "proyecto"}}.items():
        cliente.get(CATALOG_URL, params=filtros)  # calentamiento
        tiempos = []
        for _ in range(CONSULTAS_POR_USUARIO * 2):
            inicio = time.perf_counter()
            assert cliente.get(CATALOG_URL, params={"limit": 10, **filtros}).status_code == 200
            tiempos.append((time.perf_counter() - inicio) * 1000)
        tiempos.sort()
        medidas[nombre] = tiempos[int(0.95 * (len(tiempos) - 1))]
        RESULTADOS[f"{nombre}, 1 visitante"] = {
            "usuarios": 1, "n": len(tiempos), "p50": statistics.median(tiempos), "p95": medidas[nombre], "max": tiempos[-1],
        }

    assert medidas["solo texto"] <= UMBRAL_P95_MS, f"búsqueda de texto: p95={medidas['solo texto']:.1f} ms"


def teardown_module(_module):
    if not RESULTADOS:
        return
    print(
        f"\n\nPR-HU06-02 · filtros con visitantes simultáneos ({PRODUCTOS_VERIFICADOS} productos verificados, "
        f"{CONSULTAS_POR_USUARIO} consultas por visitante, umbral provisional p95 <= {UMBRAL_P95_MS:.0f} ms)"
    )
    print(f"{'escenario':32} {'visitantes':>10} {'consultas':>10} {'p50':>8} {'p95':>8} {'máx':>8}")
    for nombre, r in RESULTADOS.items():
        print(f"{nombre:32} {r['usuarios']:10d} {r['n']:10d} {r['p50']:8.2f} {r['p95']:8.2f} {r['max']:8.2f}")
