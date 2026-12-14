"""
PR-HU09-02 (PGPCECMC-116) - Rendimiento del dashboard con el volumen de datos de prueba.
Criterio: CA27, con RNF02 (rendimiento).
Responsable: Camilo Vásquez (tester). Parte de T-HU09-06 (PGPCECMC-76).

Procedimiento (Jira): cargar el dashboard con el volumen de datos de prueba bajo el escenario de
RNF02.
Resultado esperado (Jira): se cumple el umbral de respuesta y los profesores sin datos aparecen
en cero.

Volumen: la base consolidada real (scripts/demo/data, 50 docentes y 1015 obras), cargada con el
mismo script de la demo en un archivo SQLite temporal (la base en memoria de conftest no admite
peticiones simultáneas). Cada visitante abre el inicio como lo hace la página: indicadores, serie
temporal y métricas por profesor, con y sin filtros.

Escenarios:
- CP-01 (el de RNF02): 10 visitantes simultáneos con el inicio ya calculado una vez, que es el
  estado normal del sistema (el caché de T-HU09-04 solo se vacía cuando cambian los datos).
- CP-02: cada consulta calculada desde cero, una sola persona: también debe entrar en el umbral.
- CP-04 (riesgo informado, sin umbral): 10 visitantes simultáneos justo después de un cambio de
  datos, con todo el caché vacío. Todos los cálculos compiten por el mismo proceso de Python y el
  p95 ronda el umbral; se informa y solo se exige que no haya errores.

Valores PROVISIONALES de RNF02, los mismos de las otras pruebas de rendimiento: p95 <= 500 ms
(RNF02_P95_MS) con 10 visitantes simultáneos (RNF02_USUARIOS). Ejecutar con -s para ver la tabla:

    pytest tests/performance/test_pr_hu09_02_dashboard.py -s
"""

import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import metrics_cache
from scripts.demo.seed_ecmc_orcid import DEFAULT_DEPARTMENTS, DEFAULT_DUMP, apply_plan, build_plan, read_dump

UMBRAL_P95_MS = float(os.environ.get("RNF02_P95_MS", "500"))
USUARIOS = int(os.environ.get("RNF02_USUARIOS", "10"))
VISITAS_POR_USUARIO = int(os.environ.get("RNF02_VISITAS_POR_USUARIO", "4"))
DASHBOARD = ("/api/v1/metrics/overview", "/api/v1/metrics/timeline", "/api/v1/metrics/professors")
FILTROS = ({}, {"department": "Matemáticas"}, {"year_from": 2015, "year_to": 2026}, {"affiliation": "yachay"})


@pytest.fixture
def base_consolidada(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'dashboard.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Sesion = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Sesion() as db:
        apply_plan(db, build_plan(read_dump(DEFAULT_DUMP), DEFAULT_DEPARTMENTS, only_yachay=False))

    def db_de_la_prueba():
        with Sesion() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, db_de_la_prueba)
    metrics_cache.clear()
    yield
    engine.dispose()


def _p95(valores):
    return statistics.quantiles(valores, n=20)[18] if len(valores) >= 20 else max(valores)


def _visitante(numero):
    cliente = TestClient(app, raise_server_exceptions=False)
    tiempos, errores = [], 0
    for paso in range(VISITAS_POR_USUARIO):
        filtros = FILTROS[(numero + paso) % len(FILTROS)]
        for url in DASHBOARD:
            inicio = time.perf_counter()
            respuesta = cliente.get(url, params=filtros)
            tiempos.append((time.perf_counter() - inicio) * 1000)
            errores += respuesta.status_code != 200
    return tiempos, errores


def _carga_simultanea(etiqueta):
    with ThreadPoolExecutor(max_workers=USUARIOS) as pool:
        resultados = list(pool.map(_visitante, range(USUARIOS)))
    tiempos = [t for ts, _ in resultados for t in ts]
    errores = sum(e for _, e in resultados)
    p95 = _p95(tiempos)
    print(f"\nPR-HU09-02 · {etiqueta}: {len(tiempos)} consultas, {USUARIOS} visitantes: p95 {p95:.0f} ms, "
          f"mediana {statistics.median(tiempos):.0f} ms, máximo {max(tiempos):.0f} ms, errores {errores}")
    return p95, errores


def test_cp01_el_dashboard_cumple_el_umbral_con_visitantes_simultaneos(base_consolidada):
    """CP-01 · RNF02: con 10 visitantes que abren el inicio a la vez, sin errores y p95 en el umbral."""
    _visitante(0)  # alguien ya abrió el inicio: el estado normal del sistema
    for numero in range(1, len(FILTROS)):
        _visitante(numero)
    p95, errores = _carga_simultanea("inicio ya calculado")
    assert errores == 0
    assert p95 <= UMBRAL_P95_MS


def test_cp02_el_primer_calculo_sin_cache_tambien_cumple(base_consolidada):
    """CP-02 · RNF02 y T-HU09-04: cada consulta del inicio, calculada desde cero, entra en el umbral."""
    cliente = TestClient(app)
    for url in DASHBOARD:
        metrics_cache.clear()
        inicio = time.perf_counter()
        assert cliente.get(url).status_code == 200
        ms = (time.perf_counter() - inicio) * 1000
        print(f"\nPR-HU09-02 · {url} sin caché: {ms:.0f} ms")
        assert ms <= UMBRAL_P95_MS


def test_cp03_los_profesores_sin_datos_aparecen_en_cero(base_consolidada):
    """CP-03 · CA27: los 50 docentes aparecen; los 7 sin obras formales, con todo en cero."""
    filas = TestClient(app).get("/api/v1/metrics/professors").json()["items"]
    sin_obras = [f for f in filas if f["products"] == 0]
    assert len(filas) == 50
    assert len(sin_obras) == 7
    assert all(f["citations"] == 0 and f["h_index"] == 0 for f in sin_obras)


def test_cp04_riesgo_visitantes_simultaneos_con_el_cache_vacio(base_consolidada):
    """CP-04 · riesgo informado: justo después de un cambio, todos calculan a la vez. Sin errores."""
    metrics_cache.clear()
    _, errores = _carga_simultanea("caché vacío")
    assert errores == 0

