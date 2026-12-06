"""
T-HU06-04 (PGPCECMC-56) - Índices de los filtros del catálogo. Criterio CA18 de HU06.

CA18: «Dado que hay filtros activos, cuando el usuario los modifica o los limpia, entonces el
       listado se actualiza de forma coherente dentro de los tiempos de RNF02 [...]».

Se comprueba que:
  - la migración 0005 crea los índices en la BD real y los quita al revertir;
  - el modelo (lo que usan las pruebas con SQLite) y la migración declaran los mismos índices;
  - cada filtro por igualdad (tipo, profesor, línea), solo o combinado con el periodo, resuelve
    la consulta del listado y su conteo con su índice, sin recorrer el catálogo completo.
"""

import importlib.util
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select, text

from app.models.product import Product
from app.models.user import User
from app.services.catalog_service import CatalogCriteria, _catalog_conditions

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRACION = PROJECT_ROOT / "migrations" / "versions" / "0005_index_catalog_filters.py"
LINEAS = ("Ciencia de datos", "Computación científica", "Inteligencia artificial")


def _indices_de_la_migracion() -> dict[str, list[str]]:
    spec = importlib.util.spec_from_file_location("migracion_0005", MIGRACION)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.INDICES


def _config(url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def test_la_migracion_crea_los_indices_de_los_filtros_y_los_quita_al_revertir(tmp_path):
    url = f"sqlite:///{(tmp_path / 'migrada.db').as_posix()}"
    config = _config(url)
    engine = create_engine(url)

    command.upgrade(config, "head")
    creados = {i["name"]: i["column_names"] for i in inspect(engine).get_indexes("products")}
    command.downgrade(config, "0004")
    tras_revertir = {i["name"] for i in inspect(engine).get_indexes("products")}
    engine.dispose()

    for nombre, columnas in _indices_de_la_migracion().items():
        assert creados[nombre] == columnas
        assert nombre not in tras_revertir
    assert "ix_products_catalog" in tras_revertir


def test_el_modelo_y_la_migracion_declaran_los_mismos_indices():
    del_modelo = {
        indice.name: [columna.name for columna in indice.columns]
        for indice in Product.__table__.indexes
        if indice.name.startswith("ix_products_catalog_")
    }

    assert del_modelo == _indices_de_la_migracion()


@pytest.fixture
def catalogo(db_session) -> str:
    """Catálogo con productos de varios tipos, profesores, líneas y estados; devuelve un profesor."""
    autores = [User(username=f"prof{i}", email=f"prof{i}@yachaytech.edu.ec", full_name=f"Prof {i}", role="professor") for i in range(5)]
    db_session.add_all(autores)
    db_session.flush()
    db_session.add_all([
        Product(
            owner_id=autores[i % 5].id,
            school="ECMC",
            type="proyecto" if i % 4 == 0 else "publicacion",
            title=f"Obra {i}",
            authors=["María García"],
            year=2000 + i % 27,
            research_line=LINEAS[i % 3],
            project_code=f"ECMC-IDX-{i}" if i % 4 == 0 else None,
            status="verificado" if i % 5 else "cargado",
            source="manual",
            created_at=datetime(2024, 1, 1) + timedelta(minutes=i),
        )
        for i in range(300)
    ])
    db_session.commit()
    return autores[2].id


def _plan(db_session, consulta) -> str:
    sql = str(consulta.compile(db_session.bind, compile_kwargs={"literal_binds": True}))
    return " | ".join(fila[-1] for fila in db_session.execute(text(f"EXPLAIN QUERY PLAN {sql}")))


@pytest.mark.parametrize(
    "filtro, indice",
    [
        ("tipo", "ix_products_catalog_type"),
        ("profesor", "ix_products_catalog_owner"),
        ("línea", "ix_products_catalog_line"),
        ("tipo y periodo", "ix_products_catalog_type"),
        ("solo periodo", "ix_products_catalog"),
    ],
)
def test_cada_filtro_resuelve_el_listado_y_el_conteo_con_su_indice(db_session, catalogo, filtro, indice):
    criterios = {
        "tipo": CatalogCriteria(product_type="proyecto"),
        "profesor": CatalogCriteria(owner_id=catalogo),
        "línea": CatalogCriteria(research_line="Ciencia de datos"),
        "tipo y periodo": CatalogCriteria(product_type="proyecto", year_from=2010, year_to=2015),
        "solo periodo": CatalogCriteria(year_from=2010, year_to=2015),
    }[filtro]
    condiciones = _catalog_conditions(criterios)
    listado = (
        select(Product.id)
        .where(*condiciones)
        .order_by(Product.year.desc(), Product.created_at.desc(), Product.id.desc())
        .limit(10)
    )
    conteo = select(func.count()).select_from(Product).where(*condiciones)

    for consulta in (listado, conteo):
        plan = _plan(db_session, consulta)
        assert f"USING COVERING INDEX {indice} " in plan or f"USING INDEX {indice} " in plan, plan
        assert "SCAN products" not in plan, plan
