"""
Completar citas desde OpenAlex (scripts/demo/completar_openalex.py), hallazgo H-01 de la auditoría.

OpenAlex se simula: `fetch_json` recibe la URL y devuelve lo que respondería la API, con la misma
forma de `GET /works?filter=…&select=id,doi,cited_by_count,fwci,open_access,authorships`.
"""

from datetime import datetime
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.main import app
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from scripts.demo.completar_openalex import build_url, collaboration_type, complete, metrics_from_work

YACHAY = {"display_name": "Universidad Yachay Tech", "country_code": "EC"}
ESPOL = {"display_name": "Escuela Superior Politécnica del Litoral", "country_code": "EC"}
MADRID = {"display_name": "Universidad Complutense de Madrid", "country_code": "ES"}
WHEN = datetime(2026, 12, 6, 18, 0)


def _work(wid, doi, cited, institutions, fwci=1.5, is_oa=True):
    return {
        "id": f"https://openalex.org/{wid}",
        "doi": f"https://doi.org/{doi}" if doi else None,
        "cited_by_count": cited,
        "fwci": fwci,
        "open_access": {"is_oa": is_oa},
        "authorships": [{"institutions": [inst]} for inst in institutions],
    }


OPENALEX = {
    "W1": _work("W1", "10.1000/a", 12, [YACHAY, MADRID]),
    "W2": _work("W2", "10.1000/b", 3, [YACHAY, ESPOL], is_oa=False),
    "W9": _work("W9", "10.1000/c", 0, [YACHAY], fwci=0.0),  # el ID viejo W3 ya no existe: se halla por DOI
    "W4": _work("W4", "10.1000/d", 5, []),
}


class FakeOpenAlex:
    def __init__(self):
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        name, values = parse_qs(urlparse(url).query)["filter"][0].split(":", 1)
        wanted = values.split("|")
        if name == "openalex_id":
            return {"results": [OPENALEX[w] for w in wanted if w in OPENALEX]}
        by_doi = {w["doi"].removeprefix("https://doi.org/"): w for w in OPENALEX.values() if w["doi"]}
        return {"results": [by_doi[d] for d in wanted if d in by_doi]}


def _seed(db):
    owner = User(username="orcid-x", email="x@orcid-import.invalid", full_name="Ana Morales", is_active=False)
    db.add(owner)
    db.flush()

    def product(title, external_id, doi, source="orcid", **metrics):
        p = Product(owner_id=owner.id, school="ECMC", type="publicacion", title=title, authors=["Ana Morales"],
                    year=2024, research_line="Ciencia de datos", status="verificado", source=source,
                    external_id=external_id, doi=doi)
        db.add(p)
        db.flush()
        db.add(ProductBibliometrics(product_id=p.id, data_source="ECMC Consolidado", sjr_quartile="Q1", **metrics))
        return p

    items = {
        "internacional": product("A", "https://openalex.org/W1", "10.1000/a"),
        "nacional": product("B", "https://openalex.org/W2", "10.1000/b"),
        "fusionada": product("C", "https://openalex.org/W3", "10.1000/c"),
        "sin_instituciones": product("D", "doi:10.1000/d", "10.1000/d"),
        "no_encontrada": product("E", "https://openalex.org/W404", None),
        "manual": product("F", None, "10.1000/a-manual", source="manual", citations=40),
    }
    db.commit()
    return items


def test_url_por_lotes_con_filtro_y_campos():
    url = build_url("openalex_id", ["W1", "W2"], api_key="k", mailto="a@b.ec")
    query = parse_qs(urlparse(url).query)
    assert query["filter"] == ["openalex_id:W1|W2"]
    assert query["select"] == ["id,doi,cited_by_count,fwci,open_access,authorships"]
    assert query["api_key"] == ["k"] and query["mailto"] == ["a@b.ec"]


def test_tipo_de_colaboracion_segun_instituciones():
    assert collaboration_type([YACHAY, MADRID]) == "internacional"
    assert collaboration_type([YACHAY, ESPOL]) == "nacional"
    assert collaboration_type([YACHAY, YACHAY]) == "institucional"
    assert collaboration_type([]) is None
    assert metrics_from_work(OPENALEX["W1"])["countries"] == ["EC", "ES"]


def test_completa_citas_y_colaboracion_de_las_obras_importadas(db_session):
    items = _seed(db_session)
    fake = FakeOpenAlex()

    stats = complete(db_session, fetch_json=fake, now=WHEN)

    metrics = {key: db_session.get(ProductBibliometrics, p.id) for key, p in items.items()}
    assert (metrics["internacional"].citations, metrics["internacional"].collaboration_type) == (12, "internacional")
    assert metrics["internacional"].institutions == ["Universidad Yachay Tech", "Universidad Complutense de Madrid"]
    assert metrics["internacional"].is_open_access is True and metrics["internacional"].fwci == 1.5
    assert (metrics["nacional"].citations, metrics["nacional"].collaboration_type) == (3, "nacional")
    # El ID viejo no devolvió nada; se encontró por DOI. Cero citas conocidas es un dato, no un vacío.
    assert (metrics["fusionada"].citations, metrics["fusionada"].collaboration_type) == (0, "institucional")
    # Sin instituciones en OpenAlex: citas sí, colaboración sin cambiar.
    assert (metrics["sin_instituciones"].citations, metrics["sin_instituciones"].collaboration_type) == (5, None)
    assert metrics["no_encontrada"].citations is None
    # Lo registrado a mano no se toca.
    assert metrics["manual"].citations == 40 and metrics["manual"].data_source == "ECMC Consolidado"
    # El cuartil no viene de OpenAlex y se conserva; la fuente y la fecha quedan anotadas.
    assert metrics["internacional"].sjr_quartile == "Q1"
    assert metrics["internacional"].data_source == "ECMC Consolidado + OpenAlex (consulta 2026-12-06)"
    assert metrics["internacional"].retrieved_at == WHEN

    assert stats["obras importadas"] == 5
    assert stats["obras con datos de OpenAlex"] == 4
    assert stats["no encontradas en OpenAlex"] == 1
    assert stats["consultas a OpenAlex"] == 2  # una por ID y otra por DOI
    assert len(fake.urls) == 2


def test_dry_run_consulta_pero_no_escribe(db_session):
    items = _seed(db_session)

    stats = complete(db_session, fetch_json=FakeOpenAlex(), dry_run=True, now=WHEN)

    assert stats["obras con al menos una cita"] == 3
    assert db_session.get(ProductBibliometrics, items["internacional"].id).citations is None


def test_volver_a_correr_actualiza_las_citas_sin_duplicar_la_fuente(db_session):
    items = _seed(db_session)
    complete(db_session, fetch_json=FakeOpenAlex(), now=WHEN)
    OPENALEX["W1"]["cited_by_count"] = 15
    try:
        complete(db_session, fetch_json=FakeOpenAlex(), now=datetime(2027, 1, 10))
    finally:
        OPENALEX["W1"]["cited_by_count"] = 12

    row = db_session.get(ProductBibliometrics, items["internacional"].id)
    assert row.citations == 15
    assert row.data_source == "ECMC Consolidado + OpenAlex (consulta 2027-01-10)"


def test_las_estadisticas_muestran_citas_e_indice_h(db_session):
    _seed(db_session)
    complete(db_session, fetch_json=FakeOpenAlex(), now=WHEN)

    overview = TestClient(app).get("/api/v1/metrics/overview").json()

    # Citas conocidas: 12, 3, 0 y 5 de las importadas, más las 40 escritas a mano.
    assert overview["citations_total"] == 60
    assert overview["products_with_citations"] == 5
    assert overview["h_index"] == 3
    assert overview["international_share"] == 0.3333
