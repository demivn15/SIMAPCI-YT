"""
PR-HU09-01 (PGPCECMC-115) - Métricas del dashboard frente al cálculo manual.
Criterios: CA25 y CA26.
Responsable: Camilo Vásquez (tester). Parte de T-HU09-06 (PGPCECMC-76).

Procedimiento (Jira): cargar un conjunto de datos de citas conocido y comparar las métricas del
dashboard con el cálculo manual.
Resultado esperado (Jira): publicaciones, citas e índice h coinciden con los valores esperados.

Reglas de D-HU09-01 (docs/decisiones): solo cuenta lo verificado; las citas desconocidas (NULL)
no suman ni cuentan en el índice h; una obra se acredita a cada profesor de la Escuela que la
firma. El índice h es el mayor h tal que h obras tienen al menos h citas cada una.

Datos conocidos y cálculo manual:

    Ana:   A(10, con Luis) B(8) C(5) D(4) E(3)   -> 5 obras, 30 citas, h = 4 (10, 8, 5, 4 >= 4)
    Luis:  A(10, con Ana) F(1) G(desconocidas)   -> 3 obras, 11 citas, h = 1
    Ana tiene además una obra «cargada» con 500 citas: no cuenta hasta que se verifique.
    Escuela: 7 obras verificadas, citas conocidas 10+8+5+4+3+1 = 31 en 6 obras, h = 4.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User

client = TestClient(app)


def _user(db, username, name, department):
    user = User(username=username, email=f"{username}@yachaytech.edu.ec", full_name=name, department=department)
    db.add(user)
    db.flush()
    return user


def _work(db, owner, title, authors, citations, status="verificado"):
    product = Product(owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=authors, year=2024,
                      research_line="Ciencia de datos", status=status, source="orcid")
    db.add(product)
    db.flush()
    db.add(ProductBibliometrics(product_id=product.id, citations=citations))
    return product


@pytest.fixture
def known(db_session):
    ana = _user(db_session, "ana", "Ana Morales", "Matemáticas")
    luis = _user(db_session, "luis", "Luis Paredes", "Computación")
    _work(db_session, ana, "A", ["Ana Morales", "Luis Paredes"], 10)
    for title, citations in (("B", 8), ("C", 5), ("D", 4), ("E", 3)):
        _work(db_session, ana, title, ["Ana Morales"], citations)
    _work(db_session, luis, "F", ["Luis Paredes"], 1)
    _work(db_session, luis, "G", ["Luis Paredes"], None)
    _work(db_session, ana, "Pendiente", ["Ana Morales"], 500, status="cargado")
    db_session.commit()


def _professors(params=None):
    response = client.get("/api/v1/metrics/professors", params=params)
    assert response.status_code == 200
    return {row["full_name"]: row for row in response.json()["items"]}


def _metrics(row):
    return row["products"], row["citations"], row["h_index"]


def test_cp01_publicaciones_citas_e_indice_h_por_profesor(known):
    """CP-01 · CA25: los valores de cada profesor coinciden con el cálculo manual."""
    rows = _professors()

    assert _metrics(rows["Ana Morales"]) == (5, 30, 4)
    assert _metrics(rows["Luis Paredes"]) == (3, 11, 1)
    # Luis tiene una obra con citas desconocidas: se calcula sobre 2 de sus 3 obras
    assert rows["Luis Paredes"]["products_with_citations"] == 2


def test_cp02_totales_de_la_escuela(known):
    """CP-02 · CA25: indicadores de la Escuela en el inicio."""
    overview = client.get("/api/v1/metrics/overview").json()

    assert (overview["total_products"], overview["citations_total"], overview["h_index"]) == (7, 31, 4)
    assert overview["products_with_citations"] == 6


def test_cp03_lo_no_verificado_no_cuenta(known):
    """CP-03 · CA26: la obra «cargada» de Ana (500 citas) no altera sus métricas."""
    assert _metrics(_professors()["Ana Morales"]) == (5, 30, 4)


def test_cp04_las_metricas_reflejan_un_cambio_de_citas(known, db_session):
    """CP-04 · CA26: al actualizar las citas, el dashboard muestra los datos vigentes."""
    assert _professors()["Ana Morales"]["h_index"] == 4
    for title, citations in (("D", 6), ("E", 9)):  # D pasa de 4 a 6 citas y E de 3 a 9
        obra = db_session.query(Product).filter_by(title=title).one()
        db_session.get(ProductBibliometrics, obra.id).citations = citations
    db_session.commit()

    # Ana queda con 10, 9, 8, 6 y 5 citas: 38 en total y h = 5
    assert _metrics(_professors()["Ana Morales"]) == (5, 38, 5)


def test_cp05_una_obra_que_se_verifica_suma_al_profesor_y_a_la_escuela(known, db_session):
    """CP-05 · CA26: cuando el Revisor verifica la obra pendiente, suma de inmediato."""
    _professors()
    pendiente = db_session.query(Product).filter_by(title="Pendiente").one()
    pendiente.status = "verificado"
    db_session.commit()

    # 500, 10, 8, 5, 4, 3: cuatro obras con al menos 4 citas, pero no cinco con al menos 5 -> h = 4
    assert _metrics(_professors()["Ana Morales"]) == (6, 530, 4)
    assert client.get("/api/v1/metrics/overview").json()["total_products"] == 8


def test_cp06_el_filtro_de_departamento_acredita_a_quien_firma(known):
    """CP-06 · CA25 con filtros: en Matemáticas, Ana suma sus 5 obras; Luis (Computación)
    aparece con 1, porque firma con Ana la obra A, que es de Matemáticas."""
    rows = _professors({"department": "Matemáticas"})

    assert {name: row["products"] for name, row in rows.items()} == {"Ana Morales": 5, "Luis Paredes": 1}
