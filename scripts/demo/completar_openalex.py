"""
File: completar_openalex.py
Description: Completa las citas y los indicadores de colaboración de las obras cargadas desde la
base consolidada, consultando OpenAlex por el ID OpenAlex de cada obra (o por su DOI si no tiene
ID). Hallazgo H-01 de la auditoría del 06/12/2026: el Excel consolidado no trae citas, FWCI, acceso
abierto ni instituciones, así que el dashboard mostraba citas, índice h y colaboración en cero.

Qué actualiza en `product_bibliometrics` (crea la fila si la obra no la tiene):
- `citations` y `citations_openalex`: `cited_by_count` de OpenAlex a la fecha de la consulta.
- `fwci` e `is_open_access`.
- `institutions` y `countries`: instituciones y países de los autores según OpenAlex.
- `collaboration_type`: internacional (algún país distinto de Ecuador), nacional (otra institución
  ecuatoriana) o institucional (solo Yachay Tech). Sin instituciones en OpenAlex no se cambia.
- `retrieved_at` (fecha de la consulta) y `data_source` (se anota «OpenAlex»).

Reglas:
- Solo obras importadas (`source='orcid'`, que incluye la base consolidada). Las registradas a
  mano no se tocan: sus citas las escribió el profesor.
- Las citas cambian con el tiempo: volver a correr el script las actualiza.
- Las citas son las de OpenAlex; pueden diferir de Scopus o Web of Science.
- OpenAlex sin clave comparte un presupuesto diario gratuito por IP. Toda la base cabe en unas
  25 consultas de 50 obras. Con `--api-key` (o la variable OPENALEX_API_KEY) se usa una clave propia.

Uso (desde la raíz del repo, con la base consolidada ya cargada):
    python -m scripts.demo.completar_openalex --dry-run
    python -m scripts.demo.completar_openalex
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import datetime, timezone

API_URL = "https://api.openalex.org/works"
BATCH_SIZE = 50  # máximo de valores por filtro que acepta OpenAlex en una consulta
SELECT = "id,doi,cited_by_count,fwci,open_access,authorships"
HOME_COUNTRY = "EC"
MAX_INSTITUTIONS = 60
SOURCE_LABEL = "OpenAlex"

_OPENALEX_ID = re.compile(r"openalex\.org/(W\d+)", re.IGNORECASE)

FetchJson = Callable[[str], dict]


def openalex_id(external_id: str | None) -> str | None:
    """«https://openalex.org/W123» → «W123»; None si el identificador externo no es de OpenAlex."""
    match = _OPENALEX_ID.search(external_id or "")
    return match.group(1).upper() if match else None


def _chunks(items: list[str], size: int) -> Iterable[list[str]]:
    for start in range(0, len(items), size):
        yield items[start:start + size]


def default_fetch_json(url: str, retries: int = 3) -> dict:
    """GET con reintentos cuando OpenAlex está ocupado (429 o 5xx)."""
    request = urllib.request.Request(url, headers={"User-Agent": "SIMAPCI-YT (Yachay Tech)"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


def build_url(filter_name: str, values: list[str], api_key: str | None = None, mailto: str | None = None) -> str:
    params = {"filter": f"{filter_name}:{'|'.join(values)}", "select": SELECT, "per_page": str(BATCH_SIZE)}
    if api_key:
        params["api_key"] = api_key
    if mailto:
        params["mailto"] = mailto
    return f"{API_URL}?{urllib.parse.urlencode(params, safe=':|/')}"


def collaboration_type(institutions: list[dict]) -> str | None:
    """Tipo de colaboración según las instituciones de los autores."""
    if not institutions:
        return None
    if any((inst.get("country_code") or HOME_COUNTRY) != HOME_COUNTRY for inst in institutions):
        return "internacional"
    if any("yachay" not in (inst.get("display_name") or "").lower() for inst in institutions):
        return "nacional"
    return "institucional"


def metrics_from_work(work: dict) -> dict:
    """Indicadores de una obra de OpenAlex, con los nombres de `product_bibliometrics`."""
    institutions = [inst for authorship in work.get("authorships") or [] for inst in authorship.get("institutions") or []]
    names: list[str] = []
    countries: list[str] = []
    for inst in institutions:
        name = (inst.get("display_name") or "").strip()
        if name and name not in names:
            names.append(name)
        country = inst.get("country_code")
        if country and country not in countries:
            countries.append(country)
    citations = work.get("cited_by_count")
    metrics = {
        "citations": citations,
        "citations_openalex": citations,
        "fwci": work.get("fwci"),
        "is_open_access": (work.get("open_access") or {}).get("is_oa"),
    }
    if institutions:
        metrics.update({
            "institutions": names[:MAX_INSTITUTIONS],
            "countries": countries,
            "collaboration_type": collaboration_type(institutions),
        })
    return metrics


def _source_label(previous: str | None, when: datetime) -> str:
    base = (previous or "").split(f" + {SOURCE_LABEL}")[0].strip()
    label = f"{SOURCE_LABEL} (consulta {when:%Y-%m-%d})"
    return (f"{base} + {label}" if base else label)[:255]


def fetch_openalex(
    filter_name: str, values: list[str], fetch_json: FetchJson, api_key: str | None, mailto: str | None,
    works_by_id: dict[str, dict], works_by_doi: dict[str, dict],
) -> int:
    """Consulta OpenAlex en lotes y guarda cada obra por su ID y por su DOI. Devuelve las consultas hechas."""
    from app.utils.identifiers import normalize_doi

    calls = 0
    for batch in _chunks(values, BATCH_SIZE):
        calls += 1
        for work in fetch_json(build_url(filter_name, batch, api_key, mailto)).get("results") or []:
            work_id = openalex_id(work.get("id"))
            if work_id:
                works_by_id[work_id] = work
            doi = normalize_doi(work.get("doi") or "")
            if doi:
                works_by_doi[doi] = work
    return calls


def complete(
    db,
    fetch_json: FetchJson = default_fetch_json,
    api_key: str | None = None,
    mailto: str | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
) -> Counter:
    """Consulta OpenAlex y actualiza los indicadores de las obras importadas."""
    from sqlalchemy import select

    from app.models.product import Product
    from app.models.product_bibliometrics import ProductBibliometrics

    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    stats: Counter = Counter()
    products = list(db.scalars(select(Product).where(Product.source == "orcid")))
    stats["obras importadas"] = len(products)

    # Primero por ID de OpenAlex; después por DOI las obras sin ID o cuyo ID OpenAlex ya no devuelve
    # (OpenAlex fusiona registros repetidos y el ID viejo deja de existir).
    works_by_id: dict[str, dict] = {}
    works_by_doi: dict[str, dict] = {}
    by_id = sorted({wid for p in products if (wid := openalex_id(p.external_id))})
    calls = fetch_openalex("openalex_id", by_id, fetch_json, api_key, mailto, works_by_id, works_by_doi)
    by_doi = sorted({
        p.doi for p in products
        if p.doi and openalex_id(p.external_id) not in works_by_id and p.doi not in works_by_doi
    })
    calls += fetch_openalex("doi", by_doi, fetch_json, api_key, mailto, works_by_id, works_by_doi)
    stats["consultas a OpenAlex"] = calls

    metrics_rows = {m.product_id: m for m in db.scalars(select(ProductBibliometrics))}
    for product in products:
        wid = openalex_id(product.external_id)
        if not wid and not product.doi:
            stats["sin ID de OpenAlex ni DOI"] += 1
            continue
        work = works_by_id.get(wid) or works_by_doi.get(product.doi)
        if work is None:
            stats["no encontradas en OpenAlex"] += 1
            continue
        values = metrics_from_work(work)
        stats["obras con datos de OpenAlex"] += 1
        if values.get("citations"):
            stats["obras con al menos una cita"] += 1
        if dry_run:
            continue
        row = metrics_rows.get(product.id)
        if row is None:
            row = ProductBibliometrics(product_id=product.id)
            db.add(row)
            metrics_rows[product.id] = row
        for name, value in values.items():
            setattr(row, name, value)
        row.retrieved_at = now
        row.data_source = _source_label(row.data_source, now)
    if not dry_run:
        db.commit()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Completa las citas de las obras importadas consultando OpenAlex.")
    parser.add_argument("--dry-run", action="store_true", help="Consultar y mostrar el resumen sin escribir en la BD")
    parser.add_argument("--api-key", default=os.environ.get("OPENALEX_API_KEY"),
                        help="Clave de OpenAlex (opcional; también OPENALEX_API_KEY)")
    parser.add_argument("--mailto", default=os.environ.get("OPENALEX_MAILTO"),
                        help="Correo de contacto para OpenAlex (opcional)")
    args = parser.parse_args(argv)

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        stats = complete(db, api_key=args.api_key, mailto=args.mailto, dry_run=args.dry_run)
    for key, value in stats.items():
        print(f"{key}: {value}")
    if args.dry_run:
        print("\n--dry-run: no se escribió nada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
