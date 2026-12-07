"""
PR-HU09-01 (PGPCECMC-115) - Métricas del dashboard frente al cálculo manual.
Criterios: CA25, CA26 (y CA27 para los profesores sin datos).
Responsable: Camilo Vásquez (tester). Parte de T-HU09-06 (PGPCECMC-76).

Procedimiento (Jira): cargar un conjunto de datos de citas conocido y comparar las métricas del
dashboard con el cálculo manual.
Resultado esperado (Jira): publicaciones, citas e índice h coinciden con los valores esperados.

Datos conocidos (cálculo manual en los comentarios). El índice h es el mayor h tal que h obras
tienen al menos h citas cada una; las citas desconocidas no cuentan.

    Ana:   A(10) B(8) C(5) D(4) E(3)            -> 5 obras, 30 citas, h = 4
    Luis:  A(10, coautor) F(1) G(desconocida)   -> 3 obras, 11 citas, h = 1
    Eva:   sin obras                            -> 0, 0, 0 (CA27)
    Pendiente de Ana con 500 citas: no cuenta (no está verificada).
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


def _work(db, owner, title, authors, citations, year=2024, status="verificado"):
    product = Product(owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=authors, year=year,
                      research_line="Ciencia de datos", status=status, source="orcid")
    db.add(product)
    db.flush()
    db.add(ProductBibliometrics(product_id=product.id, citations=citations))
    return product


@pytest.fixture
def known(db_session):
    ana = _user(db_session, "ana", "Ana Morales", "Matemáticas")
    luis = _user(db_session, "luis", "Luis Paredes", "Computación")
    _user(db_session, "eva", "Eva Ruiz", "Matemáticas")
    _work(db_session, ana, "A", ["Ana Morales", "Luis Paredes"], 10)
    for title, cites in (("B", 8), ("C", 5), ("D", 4), ("E", 3)):
        _work(db_session, ana, title, ["Ana Morales"], cites)
    _work(db_session, luis, "F", ["Luis Paredes"], 1)
    _work(db_session, luis, "G", ["Luis Paredes"], None)
    _work(db_session, ana, "Pendiente", ["Ana Morales"], 500, status="cargado")
    db_session.commit()
    return {"ana": ana, "luis": luis}


def _by_name():
    return {row["full_name"]: row for row in client.get("/api/v1/metrics/professors").json()["items"]}


def test_cp01_publicaciones_citas_e_indice_h_por_profesor(known):
    """CP-01 · CA25: los valores por profesor coinciden con el cálculo manual."""
    rows = _by_name()
    assert (rows["Ana Morales"]["products"], rows["Ana Morales"]["citations"], rows["Ana Morales"]["h_index"]) == (5, 30, 4)
    assert (rows["Luis Paredes"]["products"], rows["Luis Paredes"]["citations"], rows["Luis Paredes"]["h_index"]) == (3, 11, 1)


def test_cp02_totales_de_la_escuela(known):
    """CP-02 · CA25: 7 obras verificadas; citas conocidas 10+8+5+4+3+1 = 31; h de la Escuela = 4."""
    overview = client.get("/api/v1/metrics/overview").json()
    assert (overview["total_products"], overview["citations_total"], overview["h_index"]) == (7, 31, 4)
    assert overview["products_with_citations"] == 6


def test_cp03_profesor_sin_obras_aparece_en_cero(known):
    """CP-03 · CA27: Eva no tiene obras y aparece con todo en cero, sin errores."""
    eva = _by_name()["Eva Ruiz"]
    assert (eva["products"], eva["citations"], eva["h_index"]) == (0, 0, 0)
    assert eva["first_year"] is None and eva["main_research_line"] is None


def test_cp04_las_metricas_reflejan_un_cambio_de_citas(known, db_session):
    """CP-04 · CA26: al actualizar las citas, el dashboard muestra los datos vigentes (con caché)."""
    assert _by_name()["Ana Morales"]["h_index"] == 4
    for title, cites in (("D", 6), ("E", 9)):  # D pasa de 4 a 6 y E de 3 a 9
        obra = db_session.query(Product).filter_by(title=title).one()
        db_session.get(ProductBibliometrics, obra.id).citations = cites
    db_session.commit()

    ana = _by_name()["Ana Morales"]
    assert (ana["citations"], ana["h_index"]) == (38, 5)  # 10, 9, 8, 6, 5 -> h = 5


def test_cp05_una_obra_nueva_verificada_suma_al_profesor(known, db_session):
    """CP-05 · CA26: una obra que el Revisor verifica suma al instante."""
    _by_name()  # deja el resultado en caché
    pendiente = db_session.query(Product).filter_by(title="Pendiente").one()
    pendiente.status = "verificado"
    db_session.commit()

    ana = _by_name()["Ana Morales"]
    assert (ana["products"], ana["citations"]) == (6, 530)


def test_cp06_filtro_por_departamento_incluye_a_los_que_no_tienen_obras(known):
    """CP-06 · CA27 con filtros: en Matemáticas aparecen Ana y Eva (en cero). Luis (Computación)
    también aparece con 1, porque firma con Ana la obra A, que es de Matemáticas."""
    rows = client.get("/api/v1/metrics/professors", params={"department": "Matemáticas"}).json()["items"]
    assert [(r["full_name"], r["products"]) for r in rows] == [("Ana Morales", 5), ("Luis Paredes", 1), ("Eva Ruiz", 0)]
