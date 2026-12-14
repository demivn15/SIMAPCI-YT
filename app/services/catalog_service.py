"""
File: catalog_service.py
Description: Consulta del catálogo consolidado - T-HU12-04 (PGPCECMC-97). Criterios CA34 y CA36.

«Catálogo consolidado» = los productos en estado «verificado», vengan de donde vengan
(T-HU12-01, regla RV-01 de HU05): una publicación manual que el Comité Revisor aprobó
(CA36) y una obra importada de ORCID, que nace verificada sin pasar por revisión (CA34).
Las pendientes y las rechazadas se conservan para seguimiento, pero fuera del catálogo.

Esta es la OTRA mitad de la aprobación: hasta ahora la decisión del Comité solo cambiaba
una columna y avisaba al autor que su producto quedaba «incorporado al catálogo
consolidado», pero no existía ninguna consulta capaz de mostrarlo. Aquí vive esa consulta,
en un único punto, para que la definición de «catálogo» no se repita en cada pantalla que
lo necesite (la vista pública de HU05 y sus filtros de HU06 se construyen sobre esto).
"""

from dataclasses import dataclass
from unicodedata import category, normalize

from sqlalchemy import Select, String, cast, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User
from app.schemas.product import OTHER_RESEARCH_LINE, RESEARCH_LINES
from app.services.product_identity_service import PUBLIC_STATUS

# Un solo lugar define qué entra al catálogo. Se reutiliza el estado público de HU07/HU05
# (PUBLIC_STATUS) en vez de escribir «verificado» otra vez: si la regla cambia, cambia una vez.
CATALOG_STATUS = PUBLIC_STATUS


@dataclass(frozen=True)
class CatalogCriteria:
    """Filtros opcionales para la consulta pública del catálogo."""

    q: str | None = None
    product_type: str | None = None
    owner_id: str | None = None
    year_from: int | None = None
    year_to: int | None = None
    research_line: str | None = None


_ACCENT_REPLACEMENTS = (
    ("á", "a"),
    ("à", "a"),
    ("ä", "a"),
    ("â", "a"),
    ("ã", "a"),
    ("å", "a"),
    ("é", "e"),
    ("è", "e"),
    ("ë", "e"),
    ("ê", "e"),
    ("í", "i"),
    ("ì", "i"),
    ("ï", "i"),
    ("î", "i"),
    ("ó", "o"),
    ("ò", "o"),
    ("ö", "o"),
    ("ô", "o"),
    ("õ", "o"),
    ("ú", "u"),
    ("ù", "u"),
    ("ü", "u"),
    ("û", "u"),
    ("ñ", "n"),
    ("ç", "c"),
)


def _normalize_text(value: str) -> str:
    return "".join(char for char in normalize("NFD", value.lower()) if category(char) != "Mn")


def _normalized_column(column):
    expression = func.lower(cast(column, String))
    for accented, unaccented in _ACCENT_REPLACEMENTS:
        expression = func.replace(expression, accented, unaccented)
        # JSON may store Unicode letters as escaped sequences (for example, on SQLite).
        expression = func.replace(expression, f"\\u{ord(accented):04x}", unaccented)
    return expression


def _catalog_conditions(filters: CatalogCriteria) -> list[ColumnElement[bool]]:
    conditions = [Product.status == CATALOG_STATUS]

    if filters.q:
        search = _normalize_text(filters.q.strip())
        searchable_columns = (
            Product.title,
            Product.authors,
            Product.doi,
            Product.venue,
            Product.project_code,
        )
        conditions.append(
            or_(
                *(
                    _normalized_column(column).contains(search, autoescape=True)
                    for column in searchable_columns
                )
            )
        )
    if filters.product_type:
        conditions.append(Product.type == filters.product_type)
    if filters.owner_id:
        conditions.append(Product.owner_id == filters.owner_id)
    if filters.year_from is not None:
        conditions.append(Product.year >= filters.year_from)
    if filters.year_to is not None:
        conditions.append(Product.year <= filters.year_to)
    if filters.research_line == OTHER_RESEARCH_LINE:
        # «Otras líneas»: lo que el profesor escribió a mano (o sin clasificar), fuera del catálogo oficial.
        conditions.append(Product.research_line.notin_(RESEARCH_LINES))
    elif filters.research_line:
        conditions.append(Product.research_line == filters.research_line)

    return conditions


def count_catalog(db: Session, filters: CatalogCriteria | None = None) -> int:
    """Cuántos productos visibles coinciden con los filtros."""
    filters = filters or CatalogCriteria()
    return db.scalar(
        select(func.count()).select_from(Product).where(*_catalog_conditions(filters))
    ) or 0


def catalog_query(filters: CatalogCriteria | None = None) -> Select[tuple[Product]]:
    """Consulta filtrada del catálogo, ordenada y SIN paginar - T-HU11-02 (PGPCECMC-84).

    Es la única definición de «qué productos y en qué orden» para cualquier vista del catálogo:
    el listado de HU05/HU06 le agrega la página y la descarga de HU11 la recorre completa. Así,
    lo que se descarga es exactamente lo que se ve con esos filtros (CA16), sin una segunda
    copia de las reglas que pueda desalinearse.

    Orden: año y, dentro del mismo año, fecha de registro (la producción más reciente primero).
    El `id` desempata para que el orden sea estable entre una página y la siguiente.
    """
    filters = filters or CatalogCriteria()
    return (
        select(Product)
        .where(*_catalog_conditions(filters))
        .order_by(Product.year.desc(), Product.created_at.desc(), Product.id.desc())
    )


def list_catalog(
    db: Session,
    limit: int = 20,
    offset: int = 0,
    filters: CatalogCriteria | None = None,
) -> list[Product]:
    """Página del catálogo consolidado, de la producción más reciente a la más antigua.

    Se pagina porque el catálogo solo crece. El filtro y el orden vienen de `catalog_query`.
    """
    return list(db.scalars(catalog_query(filters).limit(limit).offset(offset)))


# --- Contenido de la descarga (HU11) ---------------------------------------------------------

# Columnas del archivo descargado, en orden fijo. Son los datos públicos de la obra: igual que
# CatalogProductResponse, NO incluyen el dueño (`owner_id`) ni el expediente de revisión
# (`reviewed_by`, `reviewed_at`, `review_reason`). Generar CSV, Excel y PDF a partir de estas
# filas es T-HU11-03 a T-HU11-05.
EXPORT_COLUMNS: tuple[str, ...] = (
    "type",
    "title",
    "authors",
    "year",
    "research_line",
    "venue",
    "doi",
    "work_type",
    "issn",
    "publisher",
    "volume",
    "issue",
    "pages",
    "research_type",
    "affiliation_type",
    "project_code",
    "project_status",
    "principal_investigator",
    "end_year",
    "citations",
    # D-27: financiamiento (migración 0008) y formulario oficial de inicio de proyectos (0010), que
    # pidió el cliente. Van al final para no mover las columnas de arriba.
    "funding_type",
    "funding_entity",
    "start_date",
    "end_date",
    "research_group",
    "cine_field",
    "in_network",
    "network_description",
    "intercultural_approach",
    "intercultural_description",
    "members",
)

AUTHORS_SEPARATOR = "; "

# Tope de filas de una descarga. El catálogo de la ECMC tiene alrededor de mil obras: el tope deja
# margen amplio y evita que una sola petición arme un archivo sin límite en memoria. Qué responder
# al usuario cuando se supera (y el manejo de volúmenes grandes en general) es T-HU11-06.
MAX_EXPORT_ROWS = 10_000

ExportRow = dict[str, str | int]


class CatalogExportTooLarge(Exception):
    """La descarga pedida supera MAX_EXPORT_ROWS. No se recorta en silencio: un archivo con una
    parte de los resultados haría creer que esa es toda la producción con esos filtros."""

    def __init__(self, limit: int):
        self.limit = limit
        super().__init__(f"La descarga supera el máximo de {limit} filas.")


def _member_label(member: dict) -> str:
    """Integrante como «Nombre (rol, institución)», sin los datos que falten."""
    extra = ", ".join(value for value in (member.get("role"), member.get("institution")) if value)
    return f"{member.get('name')} ({extra})" if extra else str(member.get("name"))


def _export_row(product: Product, citations: int | None) -> ExportRow:
    """Una fila plana. Un dato que falta queda vacío (""), nunca 0: en particular, unas citas
    desconocidas (NULL) no son «cero citas» (regla de D-HU09-01)."""
    values: dict[str, object] = {
        column: getattr(product, column)
        for column in EXPORT_COLUMNS
        if column not in ("authors", "citations", "members")
    }
    values["authors"] = AUTHORS_SEPARATOR.join(product.authors or [])
    values["citations"] = citations
    # D-27: fechas como AAAA-MM-DD e integrantes unidos como los autores.
    for column in ("start_date", "end_date"):
        values[column] = values[column].isoformat() if values[column] else None
    values["members"] = AUTHORS_SEPARATOR.join(_member_label(m) for m in product.members or []) or None
    return {column: "" if values[column] is None else values[column] for column in EXPORT_COLUMNS}


def catalog_export_rows(
    db: Session,
    filters: CatalogCriteria | None = None,
    max_rows: int = MAX_EXPORT_ROWS,
) -> list[ExportRow]:
    """Filas del catálogo filtrado para descargar - T-HU11-02 (PGPCECMC-84).

    Mismos productos y mismo orden que el listado con esos filtros (usa `catalog_query`), pero
    todas las páginas. Las citas se toman de `product_bibliometrics` con un LEFT JOIN: una obra
    sin indicadores sigue saliendo, con las citas vacías. Con filtros sin coincidencias devuelve
    una lista vacía. Lanza CatalogExportTooLarge si hay más de `max_rows` productos.
    """
    query = (
        catalog_query(filters)
        .outerjoin(ProductBibliometrics, ProductBibliometrics.product_id == Product.id)
        .add_columns(ProductBibliometrics.citations)
        .limit(max_rows + 1)  # una fila de más basta para saber si se superó el tope
    )
    rows = db.execute(query).all()
    if len(rows) > max_rows:
        raise CatalogExportTooLarge(max_rows)
    return [_export_row(product, citations) for product, citations in rows]


def list_catalog_professors(db: Session) -> list[dict[str, str]]:
    """Profesores responsables de al menos un producto publicado."""
    rows = db.execute(
        select(User.id, User.full_name)
        .join(Product, Product.owner_id == User.id)
        .where(Product.status == CATALOG_STATUS)
        .distinct()
        .order_by(User.full_name, User.id)
    )
    return [{"id": row.id, "full_name": row.full_name} for row in rows]


def catalog_year_range(db: Session) -> dict[str, int | None]:
    """Primer y último año del catálogo publicado (D-17): el periodo de HU06 debe poder abarcar
    toda la producción, que incluye obras de la trayectoria anterior a la Escuela."""
    year_min, year_max = db.execute(
        select(func.min(Product.year), func.max(Product.year)).where(Product.status == CATALOG_STATUS)
    ).one()
    return {"year_min": year_min, "year_max": year_max}


def get_catalog_product(db: Session, product_id: str) -> Product | None:
    """Un producto del catálogo, o None si no existe o todavía no está verificado.

    El estado es parte de la búsqueda, no un filtro posterior: conocer el id de un producto
    pendiente o rechazado no alcanza para leerlo, que es lo que permite enlazar sin riesgo el
    `public_product_id` de la verificación previa de HU07 (regla RU-08).
    """
    return db.scalar(
        select(Product).where(Product.id == product_id, Product.status == CATALOG_STATUS)
    )
