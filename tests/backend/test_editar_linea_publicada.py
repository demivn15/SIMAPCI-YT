"""
Cambiar la línea de investigación de una obra ya publicada (pedido del cliente).

Las obras de la base consolidada sin línea en el Excel quedan «Por clasificar». Un autor de la
obra (o el Revisor) debe poder escribirla después, solo ese campo y solo en obras publicadas.
Las obras cargadas están a nombre de un perfil técnico, así que el autor se reconoce por su
nombre en la lista de autores (o por ser el dueño, en lo registrado a mano).
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.user import User
from app.services.ldap_service import LDAPService

URL = "/api/v1/products"


def _login(monkeypatch, username="professor", full_name="Hubert Farnsworth"):
    monkeypatch.setattr(
        LDAPService,
        "authenticate_and_authorize_professor",
        classmethod(lambda cls, username, password: {
            "username": username, "full_name": full_name, "email": f"{username}@planetexpress.com",
        }),
    )
    client = TestClient(app)
    assert client.post("/api/v1/auth/login", json={"username": username, "password": "x"}).status_code == 200
    return client


def _work(db, authors, status="verificado", line="Por clasificar"):
    owner = User(username=f"orcid-{len(authors)}-{status}", email=f"{status}{len(authors)}@orcid-import.invalid",
                 full_name="Perfil técnico", is_active=False)
    db.add(owner)
    db.flush()
    product = Product(owner_id=owner.id, school="ECMC", type="publicacion", title="Modelos de epidemias",
                      authors=authors, year=2021, research_line=line, status=status, source="orcid")
    db.add(product)
    db.commit()
    return product.id


@pytest.fixture
def autor(monkeypatch):
    return _login(monkeypatch)


def test_autor_por_nombre_puede_cambiar_la_linea(autor, db_session):
    product_id = _work(db_session, ["Ana Morales", "Hubert  FARNSWORTH"])

    permiso = autor.get(f"{URL}/{product_id}/research-line").json()
    response = autor.patch(f"{URL}/{product_id}/research-line", json={"research_line": "Ciencia de datos"})

    assert permiso == {"editable": True, "research_line": "Por clasificar"}
    assert response.status_code == 200
    assert response.json()["research_line"] == "Ciencia de datos"
    assert autor.get(f"{URL}/catalog/{product_id}").json()["research_line"] == "Ciencia de datos"


def test_linea_otra_guarda_el_texto_escrito(autor, db_session):
    product_id = _work(db_session, ["Hubert Farnsworth"])

    response = autor.patch(f"{URL}/{product_id}/research-line",
                           json={"research_line": "Otra", "research_line_other": "Epidemiología matemática"})

    assert response.json()["research_line"] == "Epidemiología matemática"


@pytest.mark.parametrize("body", [
    {"research_line": "Robótica submarina"},
    {"research_line": "Otra"},
    {"research_line": "Otra", "research_line_other": "   "},
])
def test_linea_no_valida_se_rechaza(autor, db_session, body):
    product_id = _work(db_session, ["Hubert Farnsworth"])

    assert autor.patch(f"{URL}/{product_id}/research-line", json=body).status_code == 422
    assert db_session.get(Product, product_id).research_line == "Por clasificar"


def test_quien_no_es_autor_no_puede_cambiarla(autor, db_session):
    product_id = _work(db_session, ["Ana Morales"])

    permiso = autor.get(f"{URL}/{product_id}/research-line").json()
    response = autor.patch(f"{URL}/{product_id}/research-line", json={"research_line": "Ciencia de datos"})

    assert permiso["editable"] is False
    assert response.status_code == 403
    db_session.expire_all()
    assert db_session.get(Product, product_id).research_line == "Por clasificar"


def test_el_dueno_de_la_obra_puede_cambiarla(autor, db_session):
    product_id = _work(db_session, ["M. Pérez"])  # su nombre no figura así en los autores
    profesor = db_session.query(User).filter_by(username="professor").one()
    db_session.get(Product, product_id).owner_id = profesor.id
    db_session.commit()

    assert autor.get(f"{URL}/{product_id}/research-line").json()["editable"] is True


def test_solo_obras_publicadas(autor, db_session):
    product_id = _work(db_session, ["Hubert Farnsworth"], status="cargado")

    assert autor.get(f"{URL}/{product_id}/research-line").status_code == 404
    assert autor.patch(f"{URL}/{product_id}/research-line", json={"research_line": "Ciencia de datos"}).status_code == 404


def test_sin_sesion_no_se_puede(db_session):
    product_id = _work(db_session, ["Hubert Farnsworth"])

    response = TestClient(app).patch(f"{URL}/{product_id}/research-line", json={"research_line": "Ciencia de datos"})

    assert response.status_code == 401


def test_el_cambio_se_refleja_en_las_estadisticas(autor, db_session):
    product_id = _work(db_session, ["Hubert Farnsworth"])
    autor.patch(f"{URL}/{product_id}/research-line", json={"research_line": "Inteligencia artificial"})

    overview = autor.get("/api/v1/metrics/overview").json()

    assert overview["research_lines"] == [{"research_line": "Inteligencia artificial", "count": 1}]
