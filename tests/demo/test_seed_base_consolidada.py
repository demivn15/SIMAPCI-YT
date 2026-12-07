"""
Carga de la base consolidada (corte 26/11/2026) con scripts/demo/seed_ecmc_orcid.py.

Verifica lo que pidió el cliente:
- Que se migre la información completa del Excel consolidado: los 50 docentes y todas sus obras.
- Que el catálogo y las estadísticas salgan de la base de datos de la plataforma.
- Que cada obra traiga su subtipo de obra de relevancia, su afiliación y los datos de la edición.
"""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models.product import Product
from app.models.user import User
from scripts.demo.seed_ecmc_orcid import (
    DEFAULT_DEPARTMENTS,
    DEFAULT_DUMP,
    UNCLASSIFIED_LINE,
    affiliation_type_from_row,
    apply_plan,
    build_plan,
    edition_from_row,
    read_dump,
    research_line_for,
)

PUB_COLUMNS = (
    "`Investigador`, `ORCID`, `Departamento`, `Año`, `Título`, `DOI`, `Tipo`, `Revista/Conferencia`, `ISSN`, "
    "`Editorial`, `Volumen`, `Número`, `Páginas`, `Campo / Categorías`, `Área Publicación`, `Afiliado Yachay`, "
    "`Afiliaciones del docente`, `Posición del docente`, `ID OpenAlex`"
)


def _pub(orcid, title, doi, kind="journal-article", yachay="Sí", affiliations="Universidad Yachay Tech"):
    return (
        f"INSERT INTO `publicaciones` ({PUB_COLUMNS}) VALUES ('Ana Morales', '{orcid}', 'Matemáticas', 2024.0, "
        f"'{title}', '{doi}', '{kind}', 'Revista X', '1234-5678', 'Springer', '12', '3', '10-20', "
        f"'Mathematics (Q1)', 'Mathematics', '{yachay}', '{affiliations}', 'Primero', '');"
    )


def _dump(tmp_path: Path) -> Path:
    ana = "0000-0002-1825-0097"
    lines = [
        "REPLACE INTO `docentes` (`orcid`, `nombre`, `departamento`) VALUES ('0000-0002-1825-0097', 'Ana Morales', 'Matemáticas');",
        # Docente sin ORCID (identificador provisional) y sin obras formales.
        "REPLACE INTO `docentes` (`orcid`, `nombre`, `departamento`) VALUES ('ECMC-D09', 'Daniel Bolaños', 'Matemáticas');",
        _pub(ana, "Capitulo", "10.1000/cap", kind="book-chapter"),
        _pub(ana, "Actas", "10.1000/act", kind="proceedings-article",
             affiliations="Yachay Tech University; Universidad de Carabobo"),
        _pub(ana, "Externa", "10.1000/ext", kind="review", yachay="No", affiliations="Universidad de Carabobo"),
    ]
    path = tmp_path / "dump.sql"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_subtipo_afiliacion_y_edicion_de_cada_obra(tmp_path):
    plan = build_plan(read_dump(_dump(tmp_path)), ("Matemáticas",), only_yachay=False)

    by_title = {p.title: p for p in plan.products}
    assert by_title["Capitulo"].work_type == "capitulo_libro"
    assert by_title["Actas"].work_type == "proceedings"
    assert by_title["Externa"].work_type == "articulo_revision"
    assert by_title["Capitulo"].affiliation_type == "solo_yachay"
    assert by_title["Actas"].affiliation_type == "yachay_y_otra"
    assert by_title["Externa"].affiliation_type == "otra_institucion"
    assert by_title["Capitulo"].edition == {
        "issn": "1234-5678", "publisher": "Springer", "volume": "12", "issue": "3", "pages": "10-20",
    }


def test_afiliacion_con_entidades_html_no_inventa_otra_institucion():
    row = {"Afiliado Yachay": "Sí",
           "Afiliaciones del docente": "Yachay Tech University, Urcuqu&#x00ED;, Ecuador; DeepARC Research, Yachay"}
    assert affiliation_type_from_row(row) == "solo_yachay"
    assert affiliation_type_from_row({"Afiliado Yachay": "No verificable"}) == "no_verificable"
    assert edition_from_row({"ISSN": "", "Páginas": None})["issn"] is None


def test_docentes_sin_obras_tambien_tienen_perfil_y_el_id_provisional_no_es_orcid(tmp_path, db_session):
    plan = build_plan(read_dump(_dump(tmp_path)), ("Matemáticas",), only_yachay=False)
    assert plan.without_works == ["ECMC-D09"]

    stats = apply_plan(db_session, plan)

    assert stats["perfiles técnicos creados"] == 2
    daniel = db_session.scalar(select(User).where(User.full_name == "Daniel Bolaños"))
    assert daniel.orcid is None and daniel.department == "Matemáticas" and not daniel.is_active
    ana = db_session.scalar(select(User).where(User.full_name == "Ana Morales"))
    assert ana.orcid == "0000-0002-1825-0097"


def test_recarga_completa_los_datos_nuevos_en_obras_ya_cargadas(tmp_path, db_session):
    plan = build_plan(read_dump(_dump(tmp_path)), ("Matemáticas",), only_yachay=False)
    apply_plan(db_session, plan)
    # Simula obras cargadas con la versión anterior del script.
    for product in db_session.scalars(select(Product)):
        product.work_type = product.affiliation_type = product.publisher = None
    db_session.commit()

    stats = apply_plan(db_session, plan)

    assert stats["datos de obra completados"] == 3 and stats["productos creados"] == 0
    assert {p.work_type for p in db_session.scalars(select(Product))} == {"capitulo_libro", "proceedings", "articulo_revision"}


def test_la_base_consolidada_se_migra_completa_y_las_estadisticas_salen_de_la_bd(db_session):
    """Excel consolidado → volcado → BD de la plataforma: 50 docentes y todas las obras formales."""
    dump = read_dump(DEFAULT_DUMP)
    assert len(dump["docentes"]) == 50 and len(dump["publicaciones"]) == 1157

    plan = build_plan(dump, DEFAULT_DEPARTMENTS, only_yachay=False)
    consolidated = plan.skipped["filas repetidas por coautoría (consolidadas)"]
    # Ninguna fila se pierde: cada una es una obra o una coautoría de otra.
    assert len(plan.products) + consolidated == 1157
    assert sum(plan.skipped.values()) == consolidated

    apply_plan(db_session, plan)

    professors = db_session.scalar(select(func.count()).select_from(User).where(User.role == "professor"))
    assert professors == 50
    assert db_session.scalar(select(func.count()).select_from(Product)) == len(plan.products)
    assert db_session.scalar(select(func.count()).select_from(Product).where(Product.work_type.is_(None))) == 0

    client = TestClient(app)
    catalog = client.get("/api/v1/products/catalog", params={"limit": 1}).json()
    overview = client.get("/api/v1/metrics/overview").json()
    options = client.get("/api/v1/metrics/filters").json()
    assert catalog["total"] == len(plan.products)
    assert overview["total_products"] == len(plan.products)
    assert overview["year_from"] == 1987
    assert set(options["departments"]) == {"Matemáticas", "Computación", "Desarrollo Humano"}
    assert {o["value"] for o in options["contribution_types"]} == {
        "articulo", "capitulo_libro", "proceedings", "articulo_revision", "editorial", "libro",
    }
    # La línea es la sugerida por el Excel; las 361 obras sin línea quedan para escribirla a mano.
    unclassified = db_session.scalar(
        select(func.count()).select_from(Product).where(Product.research_line == UNCLASSIFIED_LINE)
    )
    assert unclassified == 361


def test_linea_del_excel_y_sin_linea_por_clasificar():
    """Con la columna del Excel manda el Excel; sin la columna (volcado anterior), las palabras clave."""
    row = {"Título": "Deep learning for crops", "Campo / Categorías": "", "Área Publicación": ""}
    assert research_line_for({**row, "Línea de investigación": "Ciencia de datos"}) == "Ciencia de datos"
    assert research_line_for({**row, "Línea de investigación": None}) == UNCLASSIFIED_LINE
    assert research_line_for({**row, "Línea de investigación": "Robótica"}) == UNCLASSIFIED_LINE
    assert research_line_for(row) == "Inteligencia artificial"


def test_actualizar_lineas_reemplaza_la_linea_de_obras_ya_cargadas(tmp_path, db_session):
    plan = build_plan(read_dump(_dump(tmp_path)), ("Matemáticas",), only_yachay=False)
    apply_plan(db_session, plan)
    for product in db_session.scalars(select(Product)):
        product.research_line = "Inteligencia artificial"  # como la dejaba la clasificación anterior
    db_session.commit()

    sin_bandera = apply_plan(db_session, plan)
    con_bandera = apply_plan(db_session, plan, update_lines=True)

    assert sin_bandera["líneas de investigación actualizadas"] == 0
    assert con_bandera["líneas de investigación actualizadas"] == 3
    assert {p.research_line for p in db_session.scalars(select(Product))} == {item.research_line for item in plan.products}
