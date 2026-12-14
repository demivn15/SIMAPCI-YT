"""
File: product_service.py
Description: Service to handle product creation, ORCID imports, and persistence (T-HU03-05, T-HU12-02, T-HU12-03, PGPCECMC-36).

El servicio no conoce HTTP: lanza excepciones de dominio y es el endpoint el que las
traduce a códigos de estado (igual que user_service.py).
"""

import unicodedata
from datetime import datetime, timezone
from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import ROLE_REVIEWER, User
from app.schemas.product import ProductCreate, ResearchLineUpdate
from app.services.notification_service import (
    PRODUCT_IMPORTED,
    PRODUCT_LOADED,
    notify_product_event,
)
from app.services.product_identity_service import find_existing_product
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

MANUAL_METRICS_SOURCE = "Registro manual del profesor"


class ProductError(Exception):
    """Error base del registro de productos."""


class InvalidOwnerError(ProductError):
    """El dueño no existe o su cuenta está desactivada."""


class DuplicateProductError(ProductError):
    """El DOI o el código de proyecto ya están registrados."""


class ProductNotFoundError(ProductError):
    """No hay ningún producto con ese identificador."""


def _name_key(name: str | None) -> str:
    """Nombre comparable: sin tildes, en minúsculas y con espacios simples."""
    text = unicodedata.normalize("NFD", name or "")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.lower().replace(",", " ").split())


class ProductService:
    @staticmethod
    def _find_duplicate(db: Session, data: ProductCreate) -> str | None:
        """Devuelve el motivo del duplicado ('doi' o 'project_code') o None si no hay.

        Delega en el verificador común de T-HU07-02 (PGPCECMC-60), el mismo que usan la
        importación ORCID y la consulta previa GET /products/exists.
        """
        check = find_existing_product(db, doi=data.doi, project_code=data.project_code)
        return check.field if check.exists else None

    @staticmethod
    def _manual_bibliometrics(product_id: str, data: ProductCreate) -> ProductBibliometrics | None:
        """Indicadores que el profesor escribió en el registro manual, o None si no escribió ninguno."""
        if data.sjr_quartile is None and data.citations is None:
            return None
        return ProductBibliometrics(
            product_id=product_id,
            sjr_quartile=data.sjr_quartile,
            citations=data.citations,
            data_source=MANUAL_METRICS_SOURCE,
        )

    @classmethod
    def create_product(cls, db: Session, owner_id: str | None, data: ProductCreate) -> Product:
        """Guarda el producto a nombre del profesor, con estado inicial 'cargado'."""

        owner = db.get(User, owner_id) if owner_id else None
        if owner is None or not owner.is_active:
            raise InvalidOwnerError("Invalid owner or inactive account.")

        duplicate = cls._find_duplicate(db, data)
        if duplicate == "doi":
            raise DuplicateProductError("A product with this DOI is already registered.")
        if duplicate == "project_code":
            raise DuplicateProductError("A project with this code is already registered.")

        product = Product(
            owner_id=owner.id,
            school=owner.school,
            status="cargado",
            source="manual",
            **data.product_columns(),
        )
        db.add(product)
        try:
            db.flush()
            # Cuartil y citas escritos a mano: así la obra suma en las estadísticas como las
            # cargadas desde la base consolidada (pedido del cliente).
            metrics = cls._manual_bibliometrics(product.id, data)
            if metrics is not None:
                db.add(metrics)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise DuplicateProductError("This DOI or project code is already registered.") from exc

        db.refresh(product)

        # T-HU08-04 y CA22: aviso de carga exitosa al autor.
        notify_product_event(db, product, PRODUCT_LOADED)

        return product

    # --- Cambio de la línea de investigación de una obra publicada (pedido del cliente) -------

    @staticmethod
    def can_edit_research_line(db: Session, product: Product, user: User | None) -> bool:
        """Puede cambiarla el Revisor o un autor de la obra.

        Las obras de la base consolidada están a nombre de un perfil técnico (no del profesor que
        inicia sesión por LDAP), así que «autor» es el dueño o quien figura por nombre en la lista
        de autores, igual que acredita las obras metrics_service.
        """
        if user is None or not user.is_active:
            return False
        if user.role == ROLE_REVIEWER or product.owner_id == user.id:
            return True
        return _name_key(user.full_name) in {_name_key(author) for author in product.authors or []}

    @classmethod
    def update_research_line(cls, db: Session, product_id: str, user: User | None, data: ResearchLineUpdate) -> Product:
        """Cambia solo la línea de investigación de una obra ya publicada (estado «verificado»)."""
        product = db.get(Product, product_id)
        if product is None or product.status != "verificado":
            raise ProductNotFoundError("Published product not found.")
        if not cls.can_edit_research_line(db, product, user):
            raise PermissionError("Only an author of the work or a reviewer can change its research line.")
        product.research_line = data.research_line
        db.commit()
        db.refresh(product)
        return product

    @classmethod
    def import_orcid_products(cls, db: Session, owner_id: str, items: list) -> list[Product]:
        """
        Importa publicaciones automáticamente desde ORCID asociándolas al profesor, 
        con origen 'orcid', estado 'verificado' (sin confirmación individual) y control de duplicados (CA34, CA37).
        """
        owner = db.get(User, owner_id) if owner_id else None
        if owner is None or not owner.is_active:
            raise InvalidOwnerError("Invalid owner or inactive account.")

        imported_products = []

        # CA37: el mismo lote puede traer la obra repetida (ORCID devuelve la misma publicación
        # con dos put-codes, o dos veces el mismo DOI). Las obras de este lote todavía no están
        # guardadas, así que find_existing_product no las ve: hay que recordarlas aquí. Sin esto,
        # el duplicado solo saltaba al confirmar, contra la restricción única, y el rollback se
        # llevaba por delante el lote entero, incluidas las obras válidas y nuevas.
        doi_del_lote: set[str] = set()
        external_ids_del_lote: set[str] = set()

        for item in items:
            # CA37 / RU-10: un DOI ya registrado (en cualquier formato) no se vuelve a importar.
            # El DOI llega normalizado por OrcidItemImport, así que comparar textos basta.
            if item.doi and (item.doi in doi_del_lote or find_existing_product(db, doi=item.doi).exists):
                continue

            if item.external_id in external_ids_del_lote:
                continue

            existing_orcid = db.scalar(
                select(Product.id).where(
                    Product.owner_id == owner.id,
                    Product.source == "orcid",
                    Product.external_id == item.external_id
                )
            )
            if existing_orcid:
                continue

            if item.doi:
                doi_del_lote.add(item.doi)
            external_ids_del_lote.add(item.external_id)

            product = Product(
                owner_id=owner.id,
                school=owner.school,
                type=item.type,
                title=item.title.strip(),
                authors=item.authors,
                year=item.year,
                research_line=item.research_line,
                abstract=item.abstract,
                doi=item.doi,
                venue=item.venue,
                source="orcid",
                external_id=item.external_id,
                status="verificado",
            )
            db.add(product)
            imported_products.append(product)

        try:
            db.commit()
            for product in imported_products:
                db.refresh(product)
        except IntegrityError as exc:
            db.rollback()
            raise DuplicateProductError("A duplicate product was detected during ORCID import.") from exc

        # T-HU08-05 y CA23: lo importado nace «verificado» sin pasar por el Comité, así que sin
        # este aviso el autor tendría un producto suyo ya verificado sin enterarse.
        for product in imported_products:
            notify_product_event(db, product, PRODUCT_IMPORTED)

        return imported_products

    @staticmethod
    def _ensure_council_member(user: User) -> None:
        """CA38: revisar es cosa del consejo, y de un consejo en funciones.

        Se exige también la cuenta activa, igual que el registro y la importación exigen que el
        dueño lo esté: el token vive hasta una hora, así que sin esta comprobación una cuenta
        dada de baja seguía aprobando y rechazando con el token que ya tenía emitido.
        """
        if user.role != "reviewer":
            raise PermissionError("User is not authorized to review products.")
        if not user.is_active:
            raise PermissionError("The council member account is inactive.")

    @classmethod
    def get_pending_queue(cls, db: Session, user: User) -> list[Product]:
        """
        Retorna la cola de productos pendientes de revisión ('cargado')
        para los miembros autorizados del consejo (CA35, CA36, CA38).
        """
        cls._ensure_council_member(user)

        return db.scalars(
            select(Product).where(Product.status == "cargado").order_by(Product.created_at.asc())
        ).all()

    @staticmethod
    def get_own_products(db: Session, owner_id: str) -> list[Product]:
        """Productos del profesor con sesión, en cualquier estado y del más reciente al más
        antiguo: así ve qué está pendiente, qué se verificó y por qué se rechazó algo (CA23)."""
        return db.scalars(
            select(Product)
            .where(Product.owner_id == owner_id)
            .order_by(Product.created_at.desc(), Product.title.asc())
        ).all()

    @classmethod
    def review_product(cls, db: Session, product_id: str, reviewer: User, decision: str, reason: str | None = None) -> Product:
        """
        Registra la decisión del consejo (aprobar 'verificado' o rechazar 'rechazado'),
        el responsable, la fecha y notifica al profesor (CA36, CA38).
        """
        cls._ensure_council_member(reviewer)

        product = db.get(Product, product_id)
        if not product:
            raise ProductNotFoundError("Product not found.")

        if product.status != "cargado":
            raise ProductError("Product has already been reviewed.")

        if decision not in ("verificado", "rechazado"):
            raise ValueError("Invalid review decision. Must be 'verificado' or 'rechazado'.")

        if decision == "rechazado" and not reason:
            raise ValueError("A reason is required when rejecting a product.")

        product.status = decision
        product.reviewed_by = reviewer.id
        # UTC sin zona, como el resto de fechas (DATETIME de MySQL); utcnow() está obsoleto
        product.reviewed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        product.review_reason = reason.strip() if reason else None

        try:
            db.commit()
            db.refresh(product)
        except Exception as exc:
            db.rollback()
            raise ProductError("Error saving review decision.") from exc

        # T-HU08-05 y CA23: el autor recibe el aviso con el nuevo estado y, si fue rechazado, el
        # motivo. La decisión ya quedó guardada, así que el evento se notifica aquí; el control de
        # unicidad de CA24 lo aplica notify_product_event.
        notify_product_event(db, product, decision, reason=product.review_reason)

        return product
