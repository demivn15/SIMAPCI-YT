"""
T-HU11-02 (PGPCECMC-84) - La descarga de HU11 reutiliza la consulta filtrada del catálogo (HU06).

Lo que se prueba es la regla de la tarea: el contenido a exportar sale de la MISMA consulta que
el listado público (`catalog_service.catalog_query`), con los mismos filtros, el mismo orden y
la misma regla de visibilidad (solo «verificado»), pero sin paginar (CA16). Generar el archivo
(CSV, Excel o PDF) es T-HU11-03 a T-HU11-05 y aquí no se prueba.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from app.services.catalog_service import (
    EXPORT_COLUMNS,
    CatalogCriteria,
    CatalogExportTooLarge,
    catalog_export_rows,
)

CATALOG_URL = "/api/v1/products/catalog"
REVIEW_REASON = "Motivo interno del Comité que no debe salir del sistema."


@pytest.fixture
def publico():
    return TestClient(app)


def _producto(owner, **campos):
    datos = {
        "owner_id": owner.id,
        "school": "ECMC",
        "type": "publicacion",
        "authors": ["Autor Único"],
        "research_line": "Ciencia de datos",
        "status": "verificado",
        "source": "manual",
    }
    datos.update(campos)
    return Product(**datos)


@pytest.fixture
def catalogo(db_session):
    """Catálogo variado: tipos, años, líneas, dos profesores, estados y citas conocidas o no."""
    ana = User(username="ana_exp", email="ana_exp@yachaytech.edu.ec", full_name="Ana Morales", role="professor")
    beto = User(username="beto_exp", email="beto_exp@yachaytech.edu.ec", full_name="Beto Salazar", role="professor")
    revisor = User(username="rev_exp", email="rev_exp@yachaytech.edu.ec", full_name="Rita Revisora", role="reviewer")
    db_session.add_all([ana, beto, revisor])
    db_session.flush()

    productos = {
        "optimizacion": _producto(
            ana,
            title="Optimización de rutas en Ibarra",
            authors=["Ana Morales", "Lucía Pérez"],
            year=2025,
            research_line="Computación científica",
            doi="10.5555/exp.2025.1",
            venue="Revista de Matemática Aplicada",
            work_type="articulo",
            issn="1234-5678",
            publisher="Editorial ECMC",
            volume="12",
            issue="3",
            pages="101-118",
            research_type="aplicada",
            affiliation_type="yachay",
            reviewed_by=revisor.id,
            review_reason=REVIEW_REASON,
        ),
        "datos_2024": _producto(ana, title="Aprendizaje con datos climáticos", year=2024, doi="10.5555/exp.2024.1"),
        "proyecto": _producto(
            beto,
            type="proyecto",
            title="Proyecto de redes de sensores",
            year=2023,
            research_line="Ciencia de datos",
            project_code="PRY-2023-01",
            project_status="activo",
            principal_investigator="Beto Salazar",
            end_year=2026,
        ),
        "antigua": _producto(beto, title="Ecuaciones diferenciales clásicas", year=2015, research_line="Ecuaciones y optimización"),
        "linea_libre": _producto(beto, title="Didáctica del cálculo", year=2020, research_line="Educación matemática"),
        "pendiente": _producto(ana, title="Optimización pendiente de revisión", year=2025, status="cargado"),
        "rechazada": _producto(
            ana, title="Optimización rechazada", year=2025, status="rechazado", review_reason=REVIEW_REASON
        ),
    }
    db_session.add_all(productos.values())
    db_session.flush()

    # Citas: conocidas (incluido un 0 real), desconocidas (NULL) y sin fila de indicadores.
    db_session.add_all(
        [
            ProductBibliometrics(product_id=productos["optimizacion"].id, citations=12),
            ProductBibliometrics(product_id=productos["datos_2024"].id, citations=None),
            ProductBibliometrics(product_id=productos["antigua"].id, citations=0),
        ]
    )
    db_session.commit()
    return {"ana": ana, "beto": beto, "revisor": revisor, **productos}


def _titulos_del_listado(publico, params):
    """Títulos que muestra el catálogo público con esos filtros, recorriendo todas las páginas."""
    titulos, offset = [], 0
    while True:
        respuesta = publico.get(CATALOG_URL, params={**params, "limit": 2, "offset": offset})
        assert respuesta.status_code == 200
        pagina = respuesta.json()
        titulos += [item["title"] for item in pagina["items"]]
        offset += 2
        if offset >= pagina["total"]:
            return titulos


def _criterios(params):
    return CatalogCriteria(
        q=params.get("q"),
        product_type=params.get("type"),
        owner_id=params.get("owner_id"),
        year_from=params.get("year_from"),
        year_to=params.get("year_to"),
        research_line=params.get("research_line"),
    )


COMBINACIONES = {
    "sin filtros": {},
    "texto sin tildes": {"q": "optimizacion"},
    "texto en autores": {"q": "lucía"},
    "tipo": {"type": "proyecto"},
    "periodo": {"year_from": 2020, "year_to": 2024},
    "línea oficial": {"research_line": "Ciencia de datos"},
    "otras líneas": {"research_line": "Otra"},
    "tipo y periodo": {"type": "publicacion", "year_from": 2024},
}


@pytest.mark.parametrize("params", COMBINACIONES.values(), ids=COMBINACIONES.keys())
def test_la_exportacion_trae_lo_mismo_que_el_listado_y_en_el_mismo_orden(db_session, publico, catalogo, params):
    """CA16: con los mismos filtros, la descarga trae exactamente lo que se ve, todas las páginas."""
    exportado = [fila["title"] for fila in catalog_export_rows(db_session, _criterios(params))]
    assert exportado == _titulos_del_listado(publico, params)
    assert exportado, "cada combinación debe tener al menos una coincidencia para que la prueba diga algo"


def test_el_filtro_por_profesor_tambien_coincide_con_el_listado(db_session, publico, catalogo):
    params = {"owner_id": catalogo["beto"].id}
    exportado = [fila["title"] for fila in catalog_export_rows(db_session, _criterios(params))]
    assert exportado == _titulos_del_listado(publico, params)
    assert len(exportado) == 3


def test_filtros_sin_coincidencias_dan_una_lista_vacia(db_session, catalogo):
    assert catalog_export_rows(db_session, CatalogCriteria(q="no existe ninguna obra así")) == []
    assert catalog_export_rows(db_session, CatalogCriteria(year_from=1900, year_to=1901)) == []


def test_solo_se_exporta_lo_verificado(db_session, catalogo):
    titulos = {fila["title"] for fila in catalog_export_rows(db_session)}
    assert "Optimización pendiente de revisión" not in titulos
    assert "Optimización rechazada" not in titulos
    assert len(titulos) == 5


def test_las_filas_tienen_las_columnas_fijas_y_ningun_dato_privado(db_session, catalogo):
    filas = catalog_export_rows(db_session)
    for fila in filas:
        assert tuple(fila) == EXPORT_COLUMNS  # mismas columnas y en el mismo orden
    privados = {"id", "owner_id", "reviewed_by", "reviewed_at", "review_reason", "status", "source", "external_id"}
    assert privados.isdisjoint(EXPORT_COLUMNS)
    contenido = " ".join(str(valor) for fila in filas for valor in fila.values())
    assert catalogo["ana"].id not in contenido
    assert catalogo["revisor"].id not in contenido
    assert REVIEW_REASON not in contenido


def test_una_fila_lleva_los_datos_publicos_de_la_obra(db_session, catalogo):
    (fila,) = catalog_export_rows(db_session, CatalogCriteria(q="rutas en ibarra"))
    assert fila == {
        "type": "publicacion",
        "title": "Optimización de rutas en Ibarra",
        "authors": "Ana Morales; Lucía Pérez",
        "year": 2025,
        "research_line": "Computación científica",
        "venue": "Revista de Matemática Aplicada",
        "doi": "10.5555/exp.2025.1",
        "work_type": "articulo",
        "issn": "1234-5678",
        "publisher": "Editorial ECMC",
        "volume": "12",
        "issue": "3",
        "pages": "101-118",
        "research_type": "aplicada",
        "affiliation_type": "yachay",
        "project_code": "",
        "project_status": "",
        "principal_investigator": "",
        "end_year": "",
        "citations": 12,
        # Columnas agregadas con el formato de proyecto (migraciones 0008 y 0010): vacías en una obra
        "funding_type": "",
        "funding_entity": "",
        "start_date": "",
        "end_date": "",
        "research_group": "",
        "cine_field": "",
        "in_network": "",
        "network_description": "",
        "intercultural_approach": "",
        "intercultural_description": "",
        "members": "",
    }


def test_un_proyecto_lleva_sus_datos_de_proyecto(db_session, catalogo):
    (fila,) = catalog_export_rows(db_session, CatalogCriteria(product_type="proyecto"))
    assert fila["project_code"] == "PRY-2023-01"
    assert fila["project_status"] == "activo"
    assert fila["principal_investigator"] == "Beto Salazar"
    assert fila["end_year"] == 2026


def test_las_citas_desconocidas_se_exportan_vacias_y_nunca_como_cero(db_session, catalogo):
    citas = {fila["title"]: fila["citations"] for fila in catalog_export_rows(db_session)}
    assert citas["Aprendizaje con datos climáticos"] == ""  # NULL en product_bibliometrics
    assert citas["Proyecto de redes de sensores"] == ""  # sin fila de indicadores (LEFT JOIN)
    assert citas["Ecuaciones diferenciales clásicas"] == 0  # un 0 conocido sigue siendo 0
    assert citas["Optimización de rutas en Ibarra"] == 12


def test_superar_el_tope_de_filas_se_informa_en_vez_de_recortar(db_session, catalogo):
    with pytest.raises(CatalogExportTooLarge) as error:
        catalog_export_rows(db_session, max_rows=4)  # hay 5 verificados
    assert error.value.limit == 4
    assert len(catalog_export_rows(db_session, max_rows=5)) == 5  # justo en el tope, se exporta todo


@pytest.mark.parametrize(
    "params",
    [{"type": "articulo"}, {"q": "x" * 121}, {"year_from": 0}, {"owner_id": "x" * 37}],
    ids=["tipo inválido", "texto largo", "año inválido", "profesor largo"],
)
def test_los_filtros_compartidos_conservan_sus_validaciones(publico, params):
    """Las validaciones se movieron a los tipos compartidos (CatalogQ, CatalogType…) sin cambiar: 422 igual que antes."""
    assert publico.get(CATALOG_URL, params=params).status_code == 422
