"""
PR-HU05-02 (PGPCECMC-108) - Prueba de rendimiento de HU05 "Visualizar la producción científica".
Rendimiento del listado paginado bajo carga y con carga doble.
Criterio: CA15, con RNF02 (rendimiento) y RNF05 (escalabilidad).
Responsable: Camilo Vásquez (tester). Parte de T-HU05-06 (PGPCECMC-52).

Procedimiento (Jira): consultar el listado paginado bajo el escenario de RNF02 y luego con el
doble de carga (RNF05).
Resultado esperado (Jira): se cumple el umbral de respuesta y no ocurren errores críticos al
duplicar la carga.

Qué mide: visitantes SIMULTÁNEOS recorriendo el listado público (GET /api/v1/products/catalog)
sobre un catálogo del tamaño de la producción real de la ECMC (1000 productos verificados, más
pendientes y rechazados que no deben salir). Primero con la carga base y luego con el doble de
visitantes a la vez. Complementa a T-HU05-04 (test_t_hu05_04_tiempos.py), que mide una petición
a la vez con el doble de REGISTROS; aquí se duplica la CONCURRENCIA.

Base de datos: un archivo SQLite temporal con el mismo esquema e índices, porque la base en
memoria de tests/conftest.py es una sola conexión y no admite peticiones simultáneas. NO incluye
la latencia de red de MySQL; esa parte se mide en el entorno de despliegue.

Valores PROVISIONALES mientras el equipo confirma RNF02 y RNF05 (ninguno está escrito en Jira ni
en el repo): p95 <= 500 ms (RNF02_P95_MS, el mismo de T-HU02-07, T-HU07-06 y T-HU05-04), carga
base de 10 visitantes simultáneos (RNF02_USUARIOS) con 10 páginas cada uno
(RNF02_PAGINAS_POR_USUARIO). Ejecutar con -s para ver la tabla:

    pytest tests/performance/test_pr_hu05_02_carga.py -s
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
PAGINAS_POR_USUARIO = int(os.environ.get("RNF02_PAGINAS_POR_USUARIO", "10"))
PRODUCTOS_VERIFICADOS = 1000
PRODUCTOS_NO_PUBLICOS = 100  # pendientes y rechazados: están en la tabla pero no en el catálogo
TAMANO_PAGINA = 10  # el que usa la pantalla (CATALOG_PAGE_SIZE)

CARGAS = {"base (RNF02)": USUARIOS_BASE, "doble (RNF05)": 2 * USUARIOS_BASE}
RESULTADOS: dict[str, dict[str, float]] = {}


@pytest.fixture
def catalogo_real(tmp_path, monkeypatch):
    """Catálogo en un archivo SQLite, con una conexión por petición como en el despliegue."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'catalogo.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Sesion = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with Sesion() as db:
        autor = User(username="autor_carga", email="autor_carga@yachaytech.edu.ec", full_name="Autor de Carga", role="professor")
        db.add(autor)
        db.flush()
        inicio = datetime(2024, 1, 1)
        estados = ["verificado"] * PRODUCTOS_VERIFICADOS + ["cargado", "rechazado"] * (PRODUCTOS_NO_PUBLICOS // 2)
        db.add_all([
            Product(
                owner_id=autor.id,
                school="ECMC",
                type="publicacion" if i % 4 else "proyecto",
                title=f"Obra de la Escuela {i}",
                authors=["María García", "Juan Pérez"],
                year=2000 + (i % 27),
                research_line="Computación científica",
                project_code=None if i % 4 else f"ECMC-CARGA-{i}",
                project_status=None if i % 4 else "activo",
                status=estado,
                source="manual",
                created_at=inicio + timedelta(minutes=i),
            )
            for i, estado in enumerate(estados)
        ])
        db.commit()

    def db_del_catalogo():
        with Sesion() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, db_del_catalogo)
    yield
    engine.dispose()


def _visitante(numero: int) -> list[tuple[float, int, int, int]]:
    """Un visitante recorre PAGINAS_POR_USUARIO páginas del listado, empezando en una distinta."""
    cliente = TestClient(app, raise_server_exceptions=False)
    paginas = PRODUCTOS_VERIFICADOS // TAMANO_PAGINA
    resultados = []
    for paso in range(PAGINAS_POR_USUARIO):
        pagina = (numero * PAGINAS_POR_USUARIO + paso) % paginas
        inicio = time.perf_counter()
        respuesta = cliente.get(CATALOG_URL, params={"limit": TAMANO_PAGINA, "offset": pagina * TAMANO_PAGINA})
        ms = (time.perf_counter() - inicio) * 1000
        cuerpo = respuesta.json() if respuesta.status_code == 200 else {}
        resultados.append((ms, respuesta.status_code, cuerpo.get("total", -1), len(cuerpo.get("items", []))))
    return resultados


def _carga(usuarios: int) -> list[tuple[float, int, int, int]]:
    with ThreadPoolExecutor(max_workers=usuarios) as pool:
        return [r for lista in pool.map(_visitante, range(usuarios)) for r in lista]


@pytest.mark.parametrize("carga", CARGAS.keys())
def test_cp01_el_listado_cumple_el_umbral_con_visitantes_simultaneos(catalogo_real, carga):
    """CP-01 · CA15, RNF02 y RNF05: con la carga base y con el doble de visitantes a la vez,
    todas las peticiones responden 200 con una página completa y el total correcto, y el p95
    queda dentro del umbral."""
    _visitante(0)  # calentamiento: la primera petición carga módulos y conexiones
    usuarios = CARGAS[carga]

    resultados = _carga(usuarios)

    tiempos = sorted(ms for ms, *_ in resultados)
    p95 = tiempos[int(0.95 * (len(tiempos) - 1))]
    RESULTADOS[carga] = {
        "usuarios": usuarios,
        "n": len(tiempos),
        "p50": statistics.median(tiempos),
        "p95": p95,
        "max": tiempos[-1],
    }
    assert len(resultados) == usuarios * PAGINAS_POR_USUARIO
    assert {codigo for _, codigo, _, _ in resultados} == {200}, "hubo errores al responder"
    assert {total for _, _, total, _ in resultados} == {PRODUCTOS_VERIFICADOS}
    assert {tamano for _, _, _, tamano in resultados} == {TAMANO_PAGINA}
    assert p95 <= UMBRAL_P95_MS, f"{carga}: p95={p95:.1f} ms"


def teardown_module(_module):
    if not RESULTADOS:
        return
    print(
        f"\n\nPR-HU05-02 · listado público con visitantes simultáneos ({PRODUCTOS_VERIFICADOS} productos "
        f"verificados, {PAGINAS_POR_USUARIO} páginas por visitante, umbral provisional p95 <= {UMBRAL_P95_MS:.0f} ms)"
    )
    print(f"{'carga':16} {'visitantes':>10} {'peticiones':>10} {'p50':>8} {'p95':>8} {'máx':>8}")
    for nombre, r in RESULTADOS.items():
        print(f"{nombre:16} {r['usuarios']:10d} {r['n']:10d} {r['p50']:8.2f} {r['p95']:8.2f} {r['max']:8.2f}")
