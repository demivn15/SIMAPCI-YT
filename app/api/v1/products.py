"""
File: app/api/v1/products.py
Description: API router for managing scientific products, ORCID imports, and council reviews (HU03, HU12).
"""
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from typing import Annotated, List, Literal

from app.api.deps import get_current_professor, get_current_reviewer, require_roles
from app.db.session import get_db
from app.models.user import User  # <-- Importamos User al inicio correctamente
from app.schemas.catalog import (
    CatalogListResponse,
    CatalogProductResponse,
    CatalogProfessorResponse,
    CatalogYearRangeResponse,
)
from app.schemas.product import (
    OTHER_RESEARCH_LINE,
    OrcidItemImport,
    ProductCreate,
    ProductExistenceResponse,
    ProductResponse,
    ResearchLineEditable,
    ResearchLineUpdate,
    ReviewDecisionSchema,
)
from app.services.catalog_service import (
    CatalogCriteria,
    catalog_year_range,
    count_catalog,
    get_catalog_product,
    list_catalog,
    list_catalog_professors,
)
from app.services import export_service
from app.services.product_identity_service import find_existing_product
from app.utils.identifiers import is_valid_doi, normalize_doi
from app.services.product_service import (
    DuplicateProductError,
    InvalidOwnerError,
    ProductError,
    ProductNotFoundError,
    ProductService,
)

router = APIRouter(prefix="/products", tags=["Products"])
logger = logging.getLogger(__name__)

# Cambiar la línea de una obra publicada: un autor (profesor) o el Revisor.
get_line_editor = require_roles("professor", "dean", "reviewer")

MAX_CATALOG_PAGE_SIZE = 100


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product_in: ProductCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_professor),
):
    """
    Register a new scientific product with initial status 'cargado', owned by the
    authenticated professor. 409 if the DOI or project code is already registered.
    """
    try:
        return ProductService.create_product(db=db, owner_id=current_user.get("user_id"), data=product_in)
    except InvalidOwnerError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DuplicateProductError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/exists", response_model=ProductExistenceResponse, status_code=status.HTTP_200_OK)
def check_product_existence(
    doi: str | None = Query(default=None, max_length=255, description="DOI en cualquier formato"),
    project_code: str | None = Query(default=None, max_length=64, description="Código del proyecto"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_professor),
):
    """
    Pre-save existence check (T-HU07-02, PGPCECMC-60; CA19, CA20, CA21).

    Lets the registration form warn the professor before submitting. It is
    informative: POST /products repeats the check and answers 409 on duplicates.
    422 if the DOI does not have the form 10.<prefix>/<suffix>.
    """
    clean_doi = normalize_doi(doi)
    if clean_doi and not is_valid_doi(clean_doi):
        raise HTTPException(
            status_code=422,  # Unprocessable Content
            detail="DOI is not valid. Expected format: 10.<prefix>/<suffix>.",
        )

    check = find_existing_product(db, doi=clean_doi, project_code=project_code)
    return ProductExistenceResponse(
        verifiable=check.verifiable,
        exists=check.exists,
        field=check.field,
        normalized_identifier=check.normalized_identifier,
        public_product_id=check.public_product_id,
    )


# Filtros públicos del catálogo (HU06) - T-HU11-02 (PGPCECMC-84).
# Cada parámetro se valida en un único lugar: el listado (/catalog) y la descarga de HU11 declaran
# estos mismos tipos, así ambos aceptan los mismos parámetros con las mismas reglas (422 si alguno
# no es válido) y no hay una segunda copia de las validaciones.
# No se usa una subdependencia (Depends) a propósito: con los dependency_overrides de las pruebas,
# FastAPI le sumaba ~2,5 ms a cada petición del listado (medido con PR-HU05-02, de rendimiento).
CatalogQ = Annotated[
    str | None, Query(max_length=120, description="Búsqueda en título, autores e identificadores")
]
CatalogType = Annotated[Literal["publicacion", "proyecto"] | None, Query()]
CatalogOwnerId = Annotated[str | None, Query(max_length=36)]
CatalogYear = Annotated[int | None, Query(ge=1, le=9999)]
CatalogResearchLine = Annotated[str | None, Query(max_length=255)]


def catalog_criteria(
    q: str | None,
    type: str | None,
    owner_id: str | None,
    year_from: int | None,
    year_to: int | None,
    research_line: str | None,
) -> CatalogCriteria:
    """Arma los criterios del catálogo con los parámetros ya validados por los tipos de arriba."""
    return CatalogCriteria(
        q=q,
        product_type=type,
        owner_id=owner_id,
        year_from=year_from,
        year_to=year_to,
        research_line=research_line,
    )


@router.get("/catalog", response_model=CatalogListResponse, status_code=status.HTTP_200_OK)
def get_consolidated_catalog(
    limit: int = Query(default=20, ge=1, le=MAX_CATALOG_PAGE_SIZE, description="Tamaño de la página"),
    offset: int = Query(default=0, ge=0, description="Cuántos productos saltar"),
    q: CatalogQ = None,
    type: CatalogType = None,
    owner_id: CatalogOwnerId = None,
    year_from: CatalogYear = None,
    year_to: CatalogYear = None,
    research_line: CatalogResearchLine = None,
    db: Session = Depends(get_db),
):
    """
    Consolidated catalogue: the verified production of the School (T-HU12-04, PGPCECMC-97).

    This is where an approval becomes visible (CA36). It holds the manual publications the
    council approved and the works imported from ORCID, which arrive verified (CA34); pending
    and rejected ones are kept for follow-up but stay out.

    Sin sesión: el catálogo es la producción publicada de la Escuela (HU05). Por eso la
    respuesta no lleva el dueño ni el expediente de revisión; ver CatalogProductResponse.
    Los filtros opcionales de HU06 se combinan con AND y se aplican antes de paginar.
    """
    filters = catalog_criteria(q, type, owner_id, year_from, year_to, research_line)
    return CatalogListResponse(
        total=count_catalog(db, filters),
        items=[
            CatalogProductResponse.model_validate(product)
            for product in list_catalog(db, limit=limit, offset=offset, filters=filters)
        ],
    )


@router.get("/catalog/professors", response_model=List[CatalogProfessorResponse], status_code=status.HTTP_200_OK)
def get_catalog_professors(db: Session = Depends(get_db)):
    """Opciones públicas de profesor para el filtro del catálogo (HU06)."""
    return list_catalog_professors(db)


@router.get("/catalog/years", response_model=CatalogYearRangeResponse, status_code=status.HTTP_200_OK)
def get_catalog_years(db: Session = Depends(get_db)):
    """Primer y último año con producción publicada, para el filtro de periodo (HU06, D-17)."""
    return catalog_year_range(db)


def _export_context(db: Session, filters: CatalogCriteria, when: datetime) -> export_service.ExportContext:
    """Título del archivo y los filtros aplicados, en palabras (van en el PDF y en el Excel)."""
    lines = []
    owner_name = None
    if filters.q:
        lines.append(f"Texto: «{filters.q}»")
    if filters.product_type:
        lines.append(f"Tipo: {export_service.TYPE_LABELS.get(filters.product_type, filters.product_type)}")
    if filters.owner_id:
        owner = db.get(User, filters.owner_id)
        owner_name = owner.full_name if owner else None
        lines.append(f"Profesor: {owner_name or 'seleccionado'}")
    if filters.year_from or filters.year_to:
        lines.append(f"Periodo: {filters.year_from or 'inicio'}–{filters.year_to or 'hoy'}")
    if filters.research_line:
        line = "Otras líneas" if filters.research_line == OTHER_RESEARCH_LINE else filters.research_line
        lines.append(f"Línea: {line}")
    title = f"Historial de producción de {owner_name}" if owner_name else "Producción científica de la ECMC"
    return export_service.ExportContext(title=title, filters=lines, generated_at=when)


@router.get("/catalog/export", status_code=status.HTTP_200_OK)
def export_filtered_catalog(
    format: Literal["csv", "xlsx", "pdf"] = Query(..., description="Formato del archivo: csv, xlsx o pdf"),
    q: str | None = Query(default=None, max_length=120),
    type: Literal["publicacion", "proyecto"] | None = Query(default=None),
    owner_id: str | None = Query(default=None, max_length=36),
    year_from: int | None = Query(default=None, ge=1, le=9999),
    year_to: int | None = Query(default=None, ge=1, le=9999),
    research_line: str | None = Query(default=None, max_length=255),
    db: Session = Depends(get_db),
):
    """
    Descarga de la vista filtrada del catálogo en CSV, Excel o PDF - HU11 (CA31, CA32, CA33).

    Usa los mismos filtros que GET /catalog (HU06), así que el archivo trae exactamente los
    productos de la vista. 404 si no hay resultados, 413 si son demasiados y 500 con un mensaje
    claro si la generación falla: nunca se entrega un archivo vacío o a medias.
    """
    filters = CatalogCriteria(
        q=q, product_type=type, owner_id=owner_id, year_from=year_from, year_to=year_to, research_line=research_line,
    )
    total = count_catalog(db, filters)
    if total == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay productos que coincidan con los filtros; no se generó ningún archivo.",
        )
    if total > export_service.MAX_EXPORT_ROWS:
        raise HTTPException(
            status_code=413,  # contenido demasiado grande (CA33, T-HU11-06)
            detail=f"La vista tiene {total} productos y el máximo por descarga es "
                   f"{export_service.MAX_EXPORT_ROWS}. Agregue filtros para reducirla.",
        )

    when = datetime.now()
    products = list_catalog(db, limit=total, offset=0, filters=filters)
    try:
        content = export_service.generate(format, products, _export_context(db, filters, when))
    except Exception:
        logger.exception("No se pudo generar la descarga en %s", format)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.",
        )
    media_type, _ = export_service.FORMATS[format]
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{export_service.filename(format, when)}"'},
    )


@router.get("/catalog/{product_id}", response_model=CatalogProductResponse, status_code=status.HTTP_200_OK)
def get_catalog_product_detail(product_id: str, db: Session = Depends(get_db)):
    """
    Detail of one product of the consolidated catalogue (T-HU12-04, PGPCECMC-97).

    404 if it does not exist or is not verified yet: a pending or rejected product is not
    readable even knowing its id, which is what makes the `public_product_id` of the HU07
    pre-save check safe to link (rule RU-08).
    """
    product = get_catalog_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found in the catalogue.")

    return product


@router.post("/orcid-import", response_model=List[ProductResponse], status_code=status.HTTP_200_OK)
def import_orcid_products(
    items: List[OrcidItemImport],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_professor),
):
    """
    Import publications automatically from ORCID for the authenticated professor 
    without requiring individual confirmation (CA34, CA37).
    """
    try:
        return ProductService.import_orcid_products(db, current_user.get("user_id"), items)
    except InvalidOwnerError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DuplicateProductError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/review-queue", response_model=List[ProductResponse], status_code=status.HTTP_200_OK)
def get_pending_review_queue(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_reviewer),
):
    """
    Get the pending review queue for authorized council members with 'reviewer' role (CA35, CA38).
    """
    user = db.get(User, current_user.get("user_id"))
    if user is None:
        # El token es válido pero la cuenta ya no existe: no se puede comprobar el rol en la BD.
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reviewer account not found.")

    try:
        return ProductService.get_pending_queue(db, user)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.patch("/{product_id}/review", response_model=ProductResponse, status_code=status.HTTP_200_OK)
def review_product_decision(
    product_id: str,
    decision_data: ReviewDecisionSchema,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_reviewer),
):
    """
    Allows an authorized council member to approve ('verificado') or reject ('rechazado')
    a pending product (CA36, CA38).

    The decision is what triggers the owner's notification (CA23, T-HU08-05): until D-05 was
    fixed this route answered 403 to council members, so the notification never fired.
    """
    reviewer = db.get(User, current_user.get("user_id"))
    if reviewer is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reviewer account not found.")

    try:
        return ProductService.review_product(
            db=db,
            product_id=product_id,
            reviewer=reviewer,
            decision=decision_data.decision,
            reason=decision_data.reason,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ProductError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{product_id}/research-line", response_model=ResearchLineEditable, status_code=status.HTTP_200_OK)
def get_research_line_permission(
    product_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_line_editor),
):
    """Si la persona con sesión puede cambiar la línea de esta obra publicada (pedido del cliente)."""
    product = get_catalog_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found in the catalogue.")
    user = db.get(User, current_user.get("user_id"))
    return ResearchLineEditable(
        editable=ProductService.can_edit_research_line(db, product, user),
        research_line=product.research_line,
    )


@router.patch("/{product_id}/research-line", response_model=CatalogProductResponse, status_code=status.HTTP_200_OK)
def update_published_research_line(
    product_id: str,
    data: ResearchLineUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_line_editor),
):
    """
    Cambia solo la línea de investigación de una obra ya publicada (estado «verificado»).

    Pedido del cliente: las obras de la base consolidada sin línea en el Excel quedan «Por
    clasificar» y un autor debe poder escribirla, con las líneas oficiales o «Otra». 404 si la obra
    no existe o no está publicada; 403 si quien pide no es autor ni Revisor.
    """
    user = db.get(User, current_user.get("user_id"))
    try:
        return ProductService.update_research_line(db, product_id, user, data)
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
