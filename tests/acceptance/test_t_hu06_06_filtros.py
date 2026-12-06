"""
T-HU06-06 (PGPCECMC-58) - Pruebas funcionales, de combinación de filtros y de rendimiento de HU06
"Filtrar la producción científica". Criterios: CA16, CA17 y CA18.
Responsable: Camilo Vásquez (tester).

Esta tarea reúne:
  - Combinación de filtros y caso vacío (CA16, CA17): PR-HU06-01 (PGPCECMC-109),
    tests/acceptance/test_pr_hu06_01.py y frontend/src/pages/PublicCatalogPage.pr-hu06-01.test.jsx.
  - Rendimiento bajo concurrencia (CA18, RNF02): PR-HU06-02 (PGPCECMC-110),
    tests/performance/test_pr_hu06_02_filtros_concurrencia.py.
  - Índices de los filtros: tests/backend/test_catalog_filter_indexes.py (T-HU06-04).
Aquí se agregan las pruebas funcionales de cada criterio de filtrado de T-HU06-02 que no cubren
las anteriores: la búsqueda de texto (F-05), la línea (F-04), la coherencia del filtro de profesor
(F-02) y que quitar filtros amplíe los resultados de forma coherente (CA18).

Ruta probada: GET /api/v1/products/catalog. La base de datos es la SQLite en memoria de
tests/conftest.py; los productos se insertan directo porque solo se prueba la lectura pública.
"""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User

CATALOG_URL = "/api/v1/products/catalog"
PROFESSORS_URL = "/api/v1/products/catalog/professors"


@pytest.fixture
def catalogo(db_session) -> dict[str, str]:
    """Obras con datos reconocibles en cada campo de búsqueda; devuelve sus ids por nombre."""
    autores = [
        User(username=f"prof{i}", email=f"prof{i}@yachaytech.edu.ec", full_name=nombre, role="professor")
        for i, nombre in enumerate(["Begoña Núñez", "Óscar Ruiz", "Inés Peña"])
    ]
    db_session.add_all(autores)
    db_session.flush()
    obras = {
        "titulo": dict(title="Optimización estocástica de redes", authors=["Óscar Ruiz"], owner=1),
        "autor": dict(title="Modelos de difusión", authors=["Begoña Núñez", "Pedro Gil"], owner=0),
        "doi": dict(title="Análisis espectral", authors=["Inés Peña"], doi="10.1016/J.JCP.2024.777", owner=2),
        "revista": dict(title="Teoría de grafos", authors=["Óscar Ruiz"], venue="Revista Matemática Andina", owner=1),
        "codigo": dict(title="Sistemas de monitoreo", authors=["Inés Peña"], type="proyecto", project_code="ECMC-2026-099", owner=2),
        "porcentaje": dict(title="Crecimiento del 100% en la cobertura", authors=["Begoña Núñez"], owner=0),
        "guion_bajo": dict(title="Variable mi_variable en Python", authors=["Begoña Núñez"], owner=0),
    }
    ids = {}
    for i, (nombre, datos) in enumerate(obras.items()):
        tipo = datos.get("type", "publicacion")
        producto = Product(
            owner_id=autores[datos["owner"]].id,
            school="ECMC",
            type=tipo,
            title=datos["title"],
            authors=datos["authors"],
            year=2018 + i,
            research_line="Ciencia de datos" if i % 2 else "Computación científica",
            doi=datos.get("doi"),
            venue=datos.get("venue"),
            project_code=datos.get("project_code"),
            project_status="activo" if tipo == "proyecto" else None,
            status="verificado",
            source="manual",
            created_at=datetime(2024, 1, 1) + timedelta(minutes=i),
        )
        db_session.add(producto)
        db_session.flush()
        ids[nombre] = producto.id
    db_session.commit()
    return ids


def _ids(**filtros) -> set[str]:
    respuesta = TestClient(app).get(CATALOG_URL, params={"limit": 100, **filtros})
    assert respuesta.status_code == 200
    return {item["id"] for item in respuesta.json()["items"]}


@pytest.mark.parametrize(
    "campo, texto",
    [
        ("titulo", "OPTIMIZACION ESTOCASTICA"),
        ("autor", "begona nunez"),
        ("doi", "10.1016/j.jcp.2024.777"),
        ("revista", "matematica andina"),
        ("codigo", "ecmc-2026-099"),
    ],
)
def test_cp01_la_busqueda_encuentra_por_cada_campo_sin_mayusculas_ni_tildes(catalogo, campo, texto):
    """CP-01 · CA16 (F-05): el texto busca en título, autores, DOI, revista y código de proyecto,
    sin distinguir mayúsculas ni tildes."""
    assert catalogo[campo] in _ids(q=texto)


def test_cp02_los_comodines_se_buscan_literalmente_y_una_comilla_no_rompe_la_consulta(catalogo):
    """CP-02 · CA17 (F-05): «%» y «_» se buscan como caracteres, no como comodines de SQL, y una
    comilla en el texto no provoca un error."""
    assert _ids(q="100%") == {catalogo["porcentaje"]}
    assert _ids(q="mi_variable") == {catalogo["guion_bajo"]}
    assert _ids(q="%") == {catalogo["porcentaje"]}
    assert _ids(q="o'brien") == set()


def test_cp03_la_linea_de_investigacion_filtra_exacto(catalogo, db_session):
    """CP-03 · CA16 y CA17 (F-04): la línea devuelve solo las obras de esa línea; una línea que
    no existe no da error, solo cero resultados."""
    esperados = {p.id for p in db_session.query(Product).filter_by(research_line="Ciencia de datos")}

    assert _ids(research_line="Ciencia de datos") == esperados
    assert _ids(research_line="Línea inexistente") == set()


def test_cp04_cada_obra_aparece_en_el_filtro_de_un_solo_profesor(catalogo):
    """CP-04 · CA16 (F-02): al filtrar por cada profesor de las opciones públicas, cada obra
    aparece exactamente una vez y entre todos suman el catálogo completo."""
    opciones = TestClient(app).get(PROFESSORS_URL).json()

    por_profesor = [_ids(owner_id=opcion["id"]) for opcion in opciones]

    todas = [obra for grupo in por_profesor for obra in grupo]
    assert len(todas) == len(set(todas)) == len(catalogo)
    assert set(todas) == _ids()


def test_cp05_quitar_filtros_amplia_los_resultados_de_forma_coherente(catalogo):
    """CP-05 · CA18: al quitar filtros uno por uno, cada listado contiene al anterior: lo que
    cumplía tres filtros sigue apareciendo con dos, con uno y sin filtros."""
    tres = _ids(type="publicacion", research_line="Computación científica", year_from=2018, year_to=2021)
    dos = _ids(type="publicacion", research_line="Computación científica")
    uno = _ids(type="publicacion")
    ninguno = _ids()

    assert tres
    assert tres <= dos <= uno <= ninguno
    assert ninguno == set(catalogo.values())
