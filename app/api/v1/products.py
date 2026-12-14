"""
File: app/api/v1/products.py
Description: API router for managing scientific products, ORCID imports, and council reviews (HU03, HU12).
"""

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
    OrcidItemImport,
    ProductCreate,
    ProductExistenceResponse,
    ProductResponse,
    ResearchLineEditable,
    ResearchLineUpdate,
    ReviewDecisionSchema,
)
from app.services.catalog_export import export_date, render_export
from app.services.catalog_service import (
    CatalogCriteria,
    CatalogExportTooLarge,
    catalog_export_rows,
    catalog_year_range,
    count_catalog,
    get_catalog_product,
    list_catalog,
    list_catalog_professors,
)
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


EXPORT_FAILED = "No se pudo generar el archivo. Inténtelo de nuevo en unos minutos."


@router.get("/catalog/export")
def export_catalog(
    format: Annotated[
        Literal["csv", "xlsx", "pdf"],
        Query(description="Formato de la descarga. Otro valor da 422."),
    ],
    q: CatalogQ = None,
    type: CatalogType = None,
    owner_id: CatalogOwnerId = None,
    year_from: CatalogYear = None,
    year_to: CatalogYear = None,
    research_line: CatalogResearchLine = None,
    db: Session = Depends(get_db),
):
    """Descarga de la producción consolidada filtrada (HU11), según docs/hu11-contrato-exportacion.md.

    Pública como el catálogo (HU05) y con los MISMOS filtros de HU06 que `/catalog` (los tipos
    compartidos y `catalog_criteria`), para que la descarga sea exactamente la vista filtrada, no
    solo la página visible (CA16). Se declara antes de `/catalog/{product_id}` para que «export» no
    se tome por un identificador.

    Respuestas (contrato, sección 2):
      * 200 con el archivo. 204 si ningún producto coincide con los filtros (sin cuerpo), para que
        la pantalla lo distinga de «la ruta no existe» (404).
      * 413 si se supera el tope de filas (CatalogExportTooLarge), en vez de recortar en silencio
        (T-HU11-06). 422 si `format` u otro parámetro no es válido (validación automática).

    Se generan los tres formatos: CSV (T-HU11-03), Excel/.xlsx (T-HU11-04) y PDF (T-HU11-05). El
    tope de volumen (10 000 filas, T-HU11-06) lo aplica `catalog_export_rows`, así que una sola
    petición nunca arma un archivo sin límite en memoria.
    """
    filters = catalog_criteria(q, type, owner_id, year_from, year_to, research_line)
    try:
        rows = catalog_export_rows(db, filters)
    except CatalogExportTooLarge as exc:
        raise HTTPException(
            status_code=413,  # Content Too Large; el nombre de la constante cambia según la versión de Starlette
            detail=(
                f"La descarga supera el máximo de {exc.limit} filas. "
                "Acote la búsqueda con los filtros."
            ),
        ) from exc

    if not rows:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    # D-23: si la generación falla o deja un archivo vacío, se informa (500 sin trazas, contrato
    # sección 2) en vez de entregar un archivo vacío o a medias como si fuera una descarga válida.
    try:
        content, media_type, extension = render_export(format, rows, filters)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=EXPORT_FAILED) from exc
    if not content:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=EXPORT_FAILED)
    filename = f"simapci-produccion-{export_date():%Y%m%d}.{extension}"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"; filename*=UTF-8\'\'{filename}'
            )
        },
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


@router.get("/mine", response_model=List[ProductResponse], status_code=status.HTTP_200_OK)
def get_my_products(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_professor),
):
    """
    Products of the signed-in professor in every status, newest first («Mis envíos»): pending
    council review, verified or rejected with its reason (CA23, CA36).
    """
    return ProductService.get_own_products(db, current_user.get("user_id"))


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
