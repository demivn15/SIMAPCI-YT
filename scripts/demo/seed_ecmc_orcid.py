"""
File: seed_ecmc_orcid.py
Author: Jhony Alfonso Peñaherrera
Description: Carga de DEMOSTRACIÓN de la producción real de la ECMC en la tabla `products`,
a partir del volcado `base_datos_emcc_yachay_actualizada.sql` (pipeline ORCID → OpenAlex →
Crossref → SCImago generado desde Streamlit).

NO es la importación oficial (HU12, `POST /products/orcid-import`): es un script local para
mostrar el catálogo con datos reales. No crea migraciones ni cambia el modelo.

Decisiones (todas «propuesta a validar con el cliente»):
- Cada obra entra como `source='orcid'` y `status='verificado'`, igual que las obras que
  importa HU12 (CA34): no pasan por el Revisor, así que `reviewed_by` queda vacío.
- El volcado no trae correo ni usuario LDAP de los profesores. Para cumplir la FK
  `products.owner_id` se crea un perfil técnico INACTIVO por profesor
  (usuario `orcid-<ORCID>`, correo `<ORCID>@orcid-import.invalid`). El dominio `.invalid` está
  reservado (RFC 2606), así que nunca coincide con un correo institucional real, y la cuenta
  inactiva no puede iniciar sesión. `--reset` borra todo lo que creó este script.
- Una obra en coautoría entre profesores de la Escuela aparece una vez por profesor en el
  volcado; aquí se consolida por DOI normalizado (o por título + año si no hay DOI). El DOI es
  único en `products`, así que la obra queda a nombre de un solo profesor y los demás
  profesores de la Escuela se listan como coautores.
- `authors` solo lleva a los profesores de la Escuela: el volcado no trae la lista completa.
- `research_line` es obligatoria y el volcado no la trae: se asigna una línea ECMC
  PROVISIONAL por palabras clave del título y del área SCImago.
- Las citas, el cuartil SJR y la colaboración van a `product_bibliometrics` (migración 0006).
  Una cita en 0 sin ID de OpenAlex se guarda como NULL (desconocida), no como 0.
- El departamento del profesor (columna `departamento` de `docentes`, enlazada por ORCID) va a
  `users.department` y el tipo de obra (columna `Tipo`) a `product_bibliometrics.contribution_type`
  (migración 0007). El tipo se guarda tal como viene de Crossref/OpenAlex, sin unificar
  sinónimos («article» y «journal-article» quedan separados).
- Volver a correr la carga completa lo que falte en registros ya existentes (departamento
  vacío, tipo vacío) sin duplicar perfiles, productos ni indicadores.

Base consolidada (corte 26/11/2026, pedido del cliente):
- Volcado `scripts/demo/data/base_datos_emcc_yachay_consolidado_26-11-2026.sql`, generado desde
  el Excel consolidado: 50 docentes de Matemáticas, Computación y Desarrollo Humano y 1157
  filas de obras formales. Por defecto se cargan los tres departamentos.
- Se crea el perfil de TODOS los docentes del volcado, también de los que no tienen obras, para
  que la plataforma tenga a los 50 y no solo a quienes publicaron.
- Los docentes sin ORCID traen un identificador provisional `ECMC-Dxx`: se usa para el usuario
  técnico, pero no se guarda en `users.orcid`, que solo admite un ORCID real.
- Cada obra lleva su subtipo de obra de relevancia (`products.work_type`, migración 0008):
  journal-article → articulo, review → articulo_revision, book-chapter → capitulo_libro,
  proceedings-article → proceedings, book → libro, editorial → editorial. El tipo original de
  Crossref/OpenAlex sigue en `product_bibliometrics.contribution_type`.
- `products.affiliation_type` sale de «Afiliado Yachay»: Sí → solo_yachay, o yachay_y_otra si
  entre las afiliaciones del docente aparece otra institución; No → otra_institucion;
  No verificable → no_verificable.
- También se guardan ISSN, editorial, volumen, número y páginas. El tipo de investigación no
  viene en el volcado: queda vacío.
- Línea de investigación: si el volcado trae la columna «Línea de investigación» (la línea sugerida
  por el Excel consolidado), se usa esa. Las obras sin línea en el Excel quedan «Por clasificar»,
  para escribirla a mano; no se adivina por palabras clave. Con un volcado sin esa columna (el
  formato anterior) se mantiene la clasificación provisional por palabras clave.
  `--actualizar-lineas` aplica estas líneas a obras ya cargadas.

Uso (desde la raíz del repo, con la BD migrada: `alembic upgrade head`):
    python -m scripts.demo.seed_ecmc_orcid --sql RUTA.sql --dry-run
    python -m scripts.demo.seed_ecmc_orcid --sql RUTA.sql
    python -m scripts.demo.seed_ecmc_orcid --reset
"""

from __future__ import annotations

import argparse
import html
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

DEFAULT_DEPARTMENTS = ("Matemáticas", "Computación", "Desarrollo Humano")
DEFAULT_DUMP = Path(__file__).resolve().parent / "data" / "base_datos_emcc_yachay_consolidado_26-11-2026.sql"
SEED_USERNAME_PREFIX = "orcid-"
SEED_EMAIL_DOMAIN = "@orcid-import.invalid"
SCHOOL = "ECMC"

LINE_EQUATIONS = "Ecuaciones diferenciales, análisis matemático, modelamiento y optimización"
LINE_DATA = "Ciencia de datos"
LINE_SCIENTIFIC = "Computación científica"
LINE_AI = "Inteligencia artificial"
LINE_IT = "Tecnologías de la información"
LINE_CTS = "Ciencia, Tecnología y Sociedad"

# Clasificación PROVISIONAL: el orden importa (la primera línea que coincide gana).
# Se busca sin tildes y en minúsculas; ver classify_research_line.
LINE_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (LINE_AI, (
        "neural", "deep learning", "machine learning", "artificial intelligence", "reinforcement",
        "fuzzy", "computer vision", "natural language", "transformer", "convolutional",
        "large language", "llm", "agents", "inteligencia artificial", "aprendizaje",
        "classification", "classifier", "detection", "recognition", "segmentation",
    )),
    (LINE_DATA, (
        "data", "dataset", "datos", "big data", "clustering", "dimensionality", "visualization", "kernel",
        "statistic", "estadistic", "mining", "forecast", "analytics", "regression",
        "time series", "bayesian", "spectral",
    )),
    (LINE_SCIENTIFIC, (
        "numerical", "numeric", "simulation", "finite element", "finite difference",
        "high performance", "parallel", "gpu", "computational", "quantum", "monte carlo",
        "iterative method", "solver", "molecular",
    )),
    (LINE_EQUATIONS, (
        "equation", "ecuacion", "differential", "optimization", "optimizacion", "stochastic",
        "controllab", "operator", "banach", "hilbert", "theorem", "manifold", "algebra",
        "topolog", "dynamical", "boundary", "nonlinear", "fractional", "mathematical model",
        "least squares", "fourier", "polynomial", "matri", "integral", "quaternion", "monogenic",
    )),
    (LINE_IT, (
        "network", "wireless", "iot", "internet of things", "software", "security", "blockchain",
        "web", "cloud", "vehicular", "uav", "5g", "6g", "communication", "information system",
        "sensor", "fanet", "manet", "routing",
    )),
    (LINE_CTS, (
        "education", "educacion", "society", "sociedad", "social", "gender", "ethic",
        "teaching", "ensenanza", "student", "estudiante", "university", "universidad",
        "policy", "sustainab", "pandemic", "covid", "cultur", "territorial",
    )),
]

# Si el título no da pistas, se usa el área SCImago de la publicación.
AREA_FALLBACK: list[tuple[str, str]] = [
    ("mathematics", LINE_EQUATIONS),
    ("social sciences", LINE_CTS),
    ("arts and humanities", LINE_CTS),
    ("computer science", LINE_IT),
    ("engineering", LINE_IT),
]
UNCLASSIFIED_LINE = "Por clasificar"
# Columna del volcado consolidado con la línea sugerida por el Excel (hoja Publicaciones).
EXCEL_LINE_COLUMN = "Línea de investigación"
OFFICIAL_LINES = (LINE_EQUATIONS, LINE_DATA, LINE_SCIENTIFIC, LINE_AI, LINE_IT, LINE_CTS)


# ---------------------------------------------------------------------------
# 1. Lectura del volcado
# ---------------------------------------------------------------------------

_INSERT = re.compile(r"^(?:REPLACE|INSERT) INTO `(\w+)` \((.*?)\) VALUES")


def read_dump(path: Path) -> dict[str, list[dict]]:
    """Lee las tablas `docentes` y `publicaciones` del volcado.

    El volcado no trae CREATE TABLE, así que no se puede ejecutar en un MySQL vacío. Se
    reconstruyen las tablas en un SQLite en memoria (misma sintaxis de INSERT con comillas
    simples dobladas) solo para leer las filas.
    """
    memory = sqlite3.connect(":memory:")
    memory.row_factory = sqlite3.Row
    created: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _INSERT.match(line)
        if not match:
            continue
        table = match.group(1)
        if table not in created:
            columns = re.findall(r"`([^`]+)`", match.group(2))
            memory.execute(f'CREATE TABLE "{table}" (' + ", ".join(f'"{c}"' for c in columns) + ")")
            created.add(table)
        memory.execute(line.replace("`", '"'))

    missing = {"docentes", "publicaciones"} - created
    if missing:
        memory.close()
        raise SystemExit(f"El volcado no contiene las tablas esperadas: {sorted(missing)}")

    def rows(table: str) -> list[dict]:
        result = []
        for row in memory.execute(f'SELECT * FROM "{table}"'):
            # MySQL escribe la barra invertida como \\; SQLite la conserva doble.
            result.append({
                key: value.replace("\\\\", "\\") if isinstance(value, str) else value
                for key, value in dict(row).items()
            })
        return result

    try:
        return {"docentes": rows("docentes"), "publicaciones": rows("publicaciones")}
    finally:
        memory.close()  # antes la conexión en memoria quedaba abierta (ResourceWarning)


# ---------------------------------------------------------------------------
# 2. Transformación a productos
# ---------------------------------------------------------------------------

def _plain(text: str | None) -> str:
    text = unicodedata.normalize("NFD", text or "")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn").lower()


def _matches(text: str, keyword: str) -> bool:
    """Coincidencia por palabra: la clave empieza en un límite de palabra, así «statistic»
    encuentra «statistical». Las claves cortas (4 letras o menos) deben ser la palabra
    completa, para que «web» no coincida con «Weber» ni «iot» con «iota»."""
    end = r"\b" if len(keyword) <= 4 else ""
    return re.search(rf"\b{re.escape(keyword)}{end}", text) is not None


def _line_for(text: str) -> str | None:
    for line, keywords in LINE_KEYWORDS:
        if any(_matches(text, keyword) for keyword in keywords):
            return line
    return None


def classify_research_line(title: str, categories: str, area: str) -> str:
    """Línea ECMC PROVISIONAL.

    Primero manda el título (es lo que describe la obra); si no da pistas, las categorías
    SCImago de la revista; y al final, el área SCImago. Sin coincidencias: «Por clasificar».
    """
    for text in (_plain(title), _plain(categories)):
        line = _line_for(text)
        if line:
            return line
    area_text = _plain(area)
    for area_key, line in AREA_FALLBACK:
        if area_key in area_text:
            return line
    return UNCLASSIFIED_LINE


def research_line_for(row: dict) -> str:
    """Línea de la obra: la del Excel si el volcado la trae; si no, la provisional por palabras clave."""
    if EXCEL_LINE_COLUMN in row:
        line = _clean(row.get(EXCEL_LINE_COLUMN))
        return line if line in OFFICIAL_LINES else UNCLASSIFIED_LINE
    return classify_research_line(row["Título"], _clean(row.get("Campo / Categorías")), _clean(row.get("Área Publicación")))


def _clean(value) -> str:
    return str(value).strip() if value not in (None, "") else ""


def _int(value) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _split(value) -> list[str] | None:
    items = [part.strip() for part in _clean(value).split(";") if part.strip()]
    return items or None


_AFFILIATION = {"Sí": "si", "No": "no", "No verificable": "no_verificable"}
_COLLABORATION = {
    "Institucional": "institucional",
    "Nacional": "nacional",
    "Internacional": "internacional",
    "No verificable": "no_verificable",
}
_OPEN_ACCESS = {"True": True, "False": False}

# Subtipo de obra de relevancia (products.work_type) según el tipo de Crossref/OpenAlex.
WORK_TYPE_BY_SOURCE = {
    "journal-article": "articulo",
    "article": "articulo",
    "review": "articulo_revision",
    "book-chapter": "capitulo_libro",
    "proceedings-article": "proceedings",
    "conference-paper": "proceedings",
    "book": "libro",
    "monograph": "libro",
    "edited-book": "libro",
    "editorial": "editorial",
}
# Segmentos de «Afiliaciones del docente» que no son otra institución.
_NOT_AN_INSTITUTION = ("yachay", "deeparc", "orcid")


def affiliation_type_from_row(row: dict) -> str | None:
    """Tipo de afiliación de la obra (products.affiliation_type) a partir del volcado."""
    yachay = _clean(row.get("Afiliado Yachay"))
    if yachay == "No":
        return "otra_institucion"
    if yachay == "No verificable":
        return "no_verificable"
    if yachay != "Sí":
        return None
    # Las afiliaciones vienen separadas por «;» y con entidades HTML (&#x00ED;) que también
    # llevan «;»: primero se decodifican y después se separan.
    segments = [s.strip() for s in html.unescape(_clean(row.get("Afiliaciones del docente"))).split(";")]
    other = [s for s in segments if s and not any(word in s.lower() for word in _NOT_AN_INSTITUTION)]
    return "yachay_y_otra" if other else "solo_yachay"


def bibliometrics_from_row(row: dict) -> dict:
    """Indicadores de una fila del volcado, listos para `product_bibliometrics`.

    Citas: el volcado guarda 0 cuando no encontró la obra en OpenAlex. Sin ID de OpenAlex, un
    0 no significa «nadie la citó», sino «no se sabe»: se guarda NULL.
    """
    citations = _int(row.get("Citas"))
    has_openalex = bool(_clean(row.get("ID OpenAlex")))
    if citations == 0 and not has_openalex:
        citations = None
    quartile = _clean(row.get("Cuartil SJR"))
    retrieved = _clean(row.get("Fecha y hora de consulta"))
    return {
        "citations": citations,
        "citations_openalex": _int(row.get("Citas OpenAlex")) if has_openalex else None,
        "citations_crossref": _int(row.get("Citas Crossref")) if citations is not None else None,
        "fwci": _float(row.get("FWCI")),
        "sjr_quartile": quartile if quartile in ("Q1", "Q2", "Q3", "Q4") else None,
        "sjr_score": _float(row.get("SJR Score")),
        "scimago_h_index": _int(row.get("H-Index Revista")),
        "is_open_access": _OPEN_ACCESS.get(_clean(row.get("Acceso abierto"))),
        "yachay_affiliation": _AFFILIATION.get(_clean(row.get("Afiliado Yachay"))),
        "collaboration_type": _COLLABORATION.get(_clean(row.get("Tipo de colaboración"))),
        "institutions": _split(row.get("Instituciones participantes")),
        "countries": _split(row.get("Países de las instituciones")),
        "contribution_type": _clean(row.get("Tipo"))[:40] or None,
        "data_source": _clean(row.get("Fuente de información"))[:255] or None,
        "retrieved_at": datetime.fromisoformat(retrieved) if retrieved else None,
    }


def edition_from_row(row: dict) -> dict:
    """Datos de la edición de la obra (columnas de `products`, migración 0008)."""
    limits = {"issn": ("ISSN", 20), "publisher": ("Editorial", 255), "volume": ("Volumen", 20),
              "issue": ("Número", 20), "pages": ("Páginas", 30)}
    return {key: _clean(row.get(column))[:size] or None for key, (column, size) in limits.items()}


def _year(value) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


@dataclass
class SeedProduct:
    owner_orcid: str
    title: str
    year: int
    doi: str | None
    venue: str | None
    research_line: str
    external_id: str
    authors: list[str] = field(default_factory=list)
    work_type: str | None = None  # subtipo de obra de relevancia (WORK_TYPE_BY_SOURCE)
    affiliation_type: str | None = None
    edition: dict = field(default_factory=dict)  # issn, publisher, volume, issue, pages
    metrics: dict = field(default_factory=dict)


@dataclass
class SeedPlan:
    professors: dict[str, str]  # orcid -> nombre
    products: list[SeedProduct]
    skipped: Counter
    departments: dict[str, str] = field(default_factory=dict)  # orcid -> departamento
    without_works: list[str] = field(default_factory=list)  # docentes sin obras formales


def build_plan(dump: dict[str, list[dict]], departments: tuple[str, ...], only_yachay: bool) -> SeedPlan:
    """Filtra, consolida coautorías y deja listo lo que se va a insertar."""
    from app.utils.identifiers import normalize_doi, normalize_orcid

    chosen_departments = departments
    names = {normalize_orcid(d["orcid"]): _clean(d["nombre"]) for d in dump["docentes"]}
    # El departamento sale de la ficha del docente; la fila de la obra es el respaldo.
    teacher_departments = {
        normalize_orcid(d["orcid"]): _clean(d.get("departamento")) for d in dump["docentes"]
    }
    skipped: Counter = Counter()
    groups: dict[str, list[dict]] = {}

    for row in dump["publicaciones"]:
        if row["Departamento"] not in departments:
            skipped["fuera de los departamentos elegidos"] += 1
            continue
        if only_yachay and row["Afiliado Yachay"] != "Sí":
            skipped["sin afiliación Yachay confirmada"] += 1
            continue
        year = _year(row["Año"])
        title = _clean(row["Título"])
        if year is None or not title:
            skipped["sin año o sin título"] += 1
            continue
        doi = normalize_doi(_clean(row["DOI"])) or None
        key = f"doi:{doi}" if doi else f"title:{_plain(title)}|{year}"
        groups.setdefault(key, []).append(row)

    products: list[SeedProduct] = []
    professors: dict[str, str] = {}
    departments: dict[str, str] = {}
    for rows in groups.values():
        # Dueño: el profesor que figura como primer autor; si ninguno, el primero del volcado.
        rows.sort(key=lambda r: r["Posición del docente"] != "Primero")
        first = rows[0]
        owner = normalize_orcid(first["ORCID"])
        authors: list[str] = []
        for row in rows:
            orcid = normalize_orcid(row["ORCID"])
            name = names.get(orcid) or _clean(row["Investigador"])
            professors[orcid] = name
            department = teacher_departments.get(orcid) or _clean(row["Departamento"])
            if department:
                departments[orcid] = department[:80]
            if name not in authors:
                authors.append(name)
        if len(rows) > 1:
            skipped["filas repetidas por coautoría (consolidadas)"] += len(rows) - 1

        doi = normalize_doi(_clean(first["DOI"])) or None
        openalex = _clean(first["ID OpenAlex"])
        external_id = (openalex or (f"doi:{doi}" if doi else f"title:{_plain(first['Título'])[:200]}"))[:255]
        products.append(SeedProduct(
            owner_orcid=owner,
            title=_clean(first["Título"])[:500],
            year=_year(first["Año"]),
            doi=doi[:255] if doi else None,
            venue=_clean(first["Revista/Conferencia"])[:500] or None,
            research_line=research_line_for(first),
            external_id=external_id,
            authors=authors,
            work_type=WORK_TYPE_BY_SOURCE.get(_clean(first["Tipo"])),
            affiliation_type=affiliation_type_from_row(first),
            edition=edition_from_row(first),
            metrics=bibliometrics_from_row(first),
        ))

    # Los docentes sin obras formales también entran: la plataforma debe tener a todos.
    without_works: list[str] = []
    for teacher in dump["docentes"]:
        orcid = normalize_orcid(teacher["orcid"])
        department = teacher_departments.get(orcid)
        if orcid not in professors and department in chosen_departments:
            professors[orcid] = names[orcid]
            departments[orcid] = department[:80]
            without_works.append(orcid)

    return SeedPlan(professors=professors, products=products, skipped=skipped, departments=departments,
                    without_works=without_works)


# ---------------------------------------------------------------------------
# 3. Escritura en la BD de la aplicación
# ---------------------------------------------------------------------------

def seed_username(orcid: str) -> str:
    return f"{SEED_USERNAME_PREFIX}{orcid.lower()}"


def apply_plan(db, plan: SeedPlan, update_lines: bool = False) -> Counter:
    """Inserta perfiles técnicos y productos. Es idempotente: lo que ya existe no se duplica.

    Si el perfil o los indicadores ya existen pero les falta un dato que esta versión del script
    sí sabe cargar (departamento, tipo de contribución), se completa sin tocar lo demás.
    """
    from sqlalchemy import select

    from app.models.product import Product
    from app.models.product_bibliometrics import ProductBibliometrics
    from app.models.user import User
    from app.utils.identifiers import is_valid_orcid

    stats: Counter = Counter()
    owner_ids: dict[str, str] = {}
    for orcid, name in plan.professors.items():
        user = db.scalar(select(User).where(User.username == seed_username(orcid)))
        department = plan.departments.get(orcid)
        if user is None:
            # Si un profesor real ya registró ese ORCID, no se repite (columna única).
            orcid_taken = is_valid_orcid(orcid) and db.scalar(select(User.id).where(User.orcid == orcid)) is not None
            user = User(
                username=seed_username(orcid),
                email=f"{orcid.lower()}{SEED_EMAIL_DOMAIN}",
                full_name=name,
                role="professor",
                is_active=False,
                school=SCHOOL,
                # Un identificador provisional (ECMC-Dxx) no es un ORCID: no se guarda como tal.
                orcid=None if orcid_taken or not is_valid_orcid(orcid) else orcid,
                department=department,
            )
            db.add(user)
            db.flush()
            stats["perfiles técnicos creados"] += 1
        elif user.department is None and department:
            user.department = department
            stats["departamentos completados"] += 1
        owner_ids[orcid] = user.id

    products_by_doi = {p.doi: p for p in db.scalars(select(Product).where(Product.doi.is_not(None)))}
    products_by_key = {(p.owner_id, p.external_id): p for p in db.scalars(select(Product))}
    metrics_by_product = {m.product_id: m for m in db.scalars(select(ProductBibliometrics))}
    seed_owner_ids = set(owner_ids.values())
    for item in plan.products:
        owner_id = owner_ids[item.owner_orcid]
        product = (products_by_doi.get(item.doi) if item.doi else None) or products_by_key.get(
            (owner_id, item.external_id)
        )
        if product is not None:
            stats["productos ya existentes (saltados)"] += 1
            if product.owner_id in seed_owner_ids and _complete_product(product, item):
                stats["datos de obra completados"] += 1
            if update_lines and product.owner_id in seed_owner_ids and product.research_line != item.research_line:
                product.research_line = item.research_line
                stats["líneas de investigación actualizadas"] += 1
        else:
            product = Product(
                owner_id=owner_id,
                school=SCHOOL,
                type="publicacion",
                title=item.title,
                authors=item.authors,
                year=item.year,
                research_line=item.research_line,
                doi=item.doi,
                venue=item.venue,
                work_type=item.work_type,
                affiliation_type=item.affiliation_type,
                **item.edition,
                status="verificado",
                source="orcid",
                external_id=item.external_id,
            )
            db.add(product)
            db.flush()
            if item.doi:
                products_by_doi[item.doi] = product
            products_by_key[(owner_id, item.external_id)] = product
            stats["productos creados"] += 1

        # Indicadores: solo para las obras de esta carga, y una sola vez (no pisa datos más nuevos).
        if product.owner_id not in seed_owner_ids or not item.metrics:
            continue
        existing = metrics_by_product.get(product.id)
        if existing is None:
            metrics_by_product[product.id] = ProductBibliometrics(product_id=product.id, **item.metrics)
            db.add(metrics_by_product[product.id])
            stats["indicadores bibliométricos creados"] += 1
        elif existing.contribution_type is None and item.metrics.get("contribution_type"):
            existing.contribution_type = item.metrics["contribution_type"]
            stats["tipos de contribución completados"] += 1

    db.commit()
    return stats


def _complete_product(product, item: SeedProduct) -> bool:
    """Completa en una obra ya cargada los datos que una versión anterior del script no traía."""
    values = {"work_type": item.work_type, "affiliation_type": item.affiliation_type, **item.edition}
    changed = False
    for name, value in values.items():
        if value is not None and getattr(product, name) is None:
            setattr(product, name, value)
            changed = True
    return changed


def reset_seed(db) -> Counter:
    """Borra solo lo que creó este script: perfiles técnicos y sus productos."""
    from sqlalchemy import delete, select

    from app.models.notification import Notification
    from app.models.product import Product
    from app.models.product_bibliometrics import ProductBibliometrics
    from app.models.user import User

    user_ids = list(db.scalars(
        select(User.id).where(
            User.username.like(f"{SEED_USERNAME_PREFIX}%"),
            User.email.like(f"%{SEED_EMAIL_DOMAIN}"),
        )
    ))
    stats: Counter = Counter()
    if user_ids:
        stats["notificaciones borradas"] = db.execute(
            delete(Notification).where(Notification.user_id.in_(user_ids))
        ).rowcount
        product_ids = select(Product.id).where(Product.owner_id.in_(user_ids))
        stats["indicadores borrados"] = db.execute(
            delete(ProductBibliometrics).where(ProductBibliometrics.product_id.in_(product_ids))
        ).rowcount
        stats["productos borrados"] = db.execute(delete(Product).where(Product.owner_id.in_(user_ids))).rowcount
        stats["perfiles técnicos borrados"] = db.execute(delete(User).where(User.id.in_(user_ids))).rowcount
    db.commit()
    return stats


def print_summary(plan: SeedPlan) -> None:
    lines = Counter(p.research_line for p in plan.products)
    print(f"Docentes:             {len(plan.professors)} ({len(plan.without_works)} sin obras formales)")
    print(f"Productos a cargar:   {len(plan.products)} "
          f"({sum(1 for p in plan.products if p.doi)} con DOI)")
    print("Por línea de investigación:")
    for line, count in lines.most_common():
        print(f"  {count:4d}  {line}")
    print("Filas descartadas o consolidadas:")
    for reason, count in plan.skipped.most_common():
        print(f"  {count:4d}  {reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga demo de la producción ECMC (no es la importación oficial).")
    parser.add_argument("--sql", type=Path, default=DEFAULT_DUMP,
                        help="Ruta del volcado (por defecto: la base consolidada en scripts/demo/data)")
    parser.add_argument("--departamentos", default=",".join(DEFAULT_DEPARTMENTS),
                        help="Departamentos a cargar, separados por coma (por defecto: los tres de la ECMC)")
    parser.add_argument("--actualizar-lineas", action="store_true",
                        help="Aplicar la línea del volcado a las obras ya cargadas (reemplaza la anterior)")
    parser.add_argument("--solo-yachay", action="store_true",
                        help="Cargar solo obras con afiliación Yachay confirmada")
    parser.add_argument("--dry-run", action="store_true", help="Mostrar el resumen sin escribir en la BD")
    parser.add_argument("--reset", action="store_true", help="Borrar todo lo que creó este script")
    args = parser.parse_args(argv)

    if args.reset:
        from app.db.session import SessionLocal
        with SessionLocal() as db:
            for key, value in reset_seed(db).items():
                print(f"{key}: {value}")
        return 0

    if not args.sql or not args.sql.is_file():
        parser.error(f"no se encontró el volcado: {args.sql} (indícalo con --sql RUTA)")

    departments = tuple(d.strip() for d in args.departamentos.split(",") if d.strip())
    plan = build_plan(read_dump(args.sql), departments, args.solo_yachay)
    print_summary(plan)
    if args.dry_run:
        print("\n--dry-run: no se escribió nada.")
        return 0

    from app.db.session import SessionLocal
    with SessionLocal() as db:
        stats = apply_plan(db, plan, update_lines=args.actualizar_lineas)
    print()
    for key, value in stats.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
