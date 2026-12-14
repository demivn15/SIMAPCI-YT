"""
Caché de las métricas del dashboard - T-HU09-04 (PGPCECMC-74).

Se reutiliza el cálculo mientras los datos no cambien, y se invalida en cuanto cambian: al guardar
desde la aplicación (evento de SQLAlchemy) y también si otro proceso modifica la BD (huella).
"""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services import metrics_cache, metrics_service

client = TestClient(app)
OVERVIEW = "/api/v1/metrics/overview"


def _seed(db, n=2):
    owner = User(username="ana", email="ana@yachaytech.edu.ec", full_name="Ana Morales")
    db.add(owner)
    db.flush()
    for i in range(n):
        db.add(Product(owner_id=owner.id, school="ECMC", type="publicacion", title=f"Obra {i}", authors=["Ana Morales"],
                       year=2024, research_line="Ciencia de datos", status="verificado", source="manual"))
    db.commit()
    return owner


def _count_calculations(monkeypatch):
    calls = {"n": 0}
    original = metrics_service.load_works

    def counting(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(metrics_service, "load_works", counting)
    return calls


def test_la_misma_consulta_se_calcula_una_sola_vez(db_session, monkeypatch):
    _seed(db_session)
    calls = _count_calculations(monkeypatch)

    first = client.get(OVERVIEW).json()
    second = client.get(OVERVIEW).json()

    assert first == second and first["total_products"] == 2
    assert calls["n"] == 1


def test_filtros_distintos_son_entradas_distintas(db_session, monkeypatch):
    _seed(db_session)
    calls = _count_calculations(monkeypatch)

    client.get(OVERVIEW)
    client.get(OVERVIEW, params={"year_from": 2020})

    assert calls["n"] == 2


def test_guardar_desde_la_aplicacion_invalida_al_instante(db_session):
    owner = _seed(db_session)
    assert client.get(OVERVIEW).json()["total_products"] == 2

    db_session.add(Product(owner_id=owner.id, school="ECMC", type="publicacion", title="Nueva", authors=["Ana Morales"],
                           year=2024, research_line="Ciencia de datos", status="verificado", source="manual"))
    db_session.commit()

    assert client.get(OVERVIEW).json()["total_products"] == 3


def test_un_cambio_hecho_por_otro_proceso_tambien_invalida(db_session):
    """Un UPDATE directo (como el del script de carga) no pasa por el evento, pero cambia la huella."""
    _seed(db_session)
    assert client.get(OVERVIEW).json()["total_products"] == 2

    db_session.execute(text("UPDATE products SET status = 'cargado', updated_at = '2099-01-01 00:00:00' WHERE title = 'Obra 0'"))
    db_session.commit()

    assert client.get(OVERVIEW).json()["total_products"] == 1


def test_lo_devuelto_es_una_copia(db_session):
    _seed(db_session)
    first = metrics_service.overview(db_session)
    first["total_products"] = 999
    assert metrics_service.overview(db_session)["total_products"] == 2
    assert metrics_cache.stats["hits"] >= 1
