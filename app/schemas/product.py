"""
File: product.py
Description: Product creation schema, ORCID import schema, review decisions, and input validations (T-HU03-04, T-HU12-02, T-HU12-03).
"""

from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.product import AFFILIATION_TYPES, FUNDING_TYPES, RESEARCH_TYPES, WORK_TYPES
from app.models.project_format import (
    CINE_FIELDS,
    MAX_PROJECT_ABSTRACT_WORDS,
    MAX_PROJECT_MEMBERS,
    MAX_PROJECT_MONTHS,
    MIN_PROJECT_MONTHS,
    PROJECT_MEMBER_ROLES,
    RESEARCH_GROUPS,
    duration_months,
)
from app.models.product_bibliometrics import QUARTILES
from app.utils.identifiers import is_valid_doi, normalize_doi, normalize_project_code

MIN_YEAR = 1900
# Un proyecto puede planificarse a varios años; más allá de esto es un error de digitación.
MAX_PROJECT_YEARS_AHEAD = 20
RESEARCH_LINES = (
    "Ecuaciones diferenciales, análisis matemático, modelamiento y optimización",
    "Ciencia de datos",
    "Computación científica",
    "Inteligencia artificial",
    "Tecnologías de la información",
    "Ciencia, Tecnología y Sociedad",
)
PROJECT_STATUSES = ("activo", "en_pausa", "finalizado", "cancelado")
# Opción «Otra» de la línea de investigación: la investigación se hizo con otra área y el
# profesor escribe la línea en `research_line_other`. Se guarda el texto escrito. En el
# catálogo, filtrar por «Otra» devuelve todo lo que no está en una línea oficial.
OTHER_RESEARCH_LINE = "Otra"

# Campos que solo tienen sentido en una obra o en un proyecto: se vacían en el otro tipo.
PUBLICATION_ONLY_FIELDS = ("doi", "venue", "work_type", "issn", "publisher", "volume", "issue", "pages",
                           "sjr_quartile", "citations")
PROJECT_ONLY_FIELDS = ("project_status", "principal_investigator", "end_year", "funding_type", "funding_entity",
                       "research_group", "in_network", "network_description", "intercultural_approach",
                       "intercultural_description", "cine_field", "start_date", "end_date", "members")


def resolve_research_line(line: str, other: str | None) -> str:
    """Línea que se guarda: una oficial o, con «Otra», el texto escrito (la oficial si coincide)."""
    if line == OTHER_RESEARCH_LINE:
        other = (other or "").strip()
        if not other:
            raise ValueError("Write the research line when choosing 'Otra'.")
        official = {item.casefold(): item for item in RESEARCH_LINES}
        return official.get(other.casefold(), other)
    if line not in RESEARCH_LINES:
        raise ValueError("Research line is not valid.")
    return line


def _choice(value: str | None, allowed: tuple[str, ...], label: str) -> str | None:
    """Un valor de catálogo opcional: vacío equivale a no indicarlo."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    if value not in allowed:
        raise ValueError(f"{label} is not valid.")
    return value


def _canonical_doi(value: str | None) -> str | None:
    """Normaliza el DOI y exige el formato 10.<prefijo>/<sufijo> (regla RU-02, T-HU07-02).

    Un texto vacío equivale a no tener DOI (CA21). Antes había tres versiones de esta
    normalización; ahora todas usan app/utils/identifiers.py.
    """
    if value is None:
        return None
    doi = normalize_doi(value)
    if not doi:
        return None
    if not is_valid_doi(doi):
        raise ValueError("DOI is not valid. Expected format: 10.<prefix>/<suffix>.")
    return doi


class ProjectMember(BaseModel):
    """Integrante del proyecto (formulario de inicio de proyectos): nombre, rol e institución."""

    name: str = Field(min_length=1, max_length=255)
    role: str | None = None
    institution: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Member name is required.")
        return value

    @field_validator("role")
    @classmethod
    def role_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, PROJECT_MEMBER_ROLES, "Member role")

    @field_validator("institution")
    @classmethod
    def institution_empty_as_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ProductCreate(BaseModel):
    type: Literal["publicacion", "proyecto"]
    title: str = Field(min_length=1, max_length=500)
    authors: list[str] = Field(min_length=1)
    year: int
    research_line: str
    # Solo con research_line="Otra": la línea escrita por el profesor.
    research_line_other: str | None = Field(default=None, max_length=255)
    research_type: str | None = None
    affiliation_type: str | None = None
    abstract: str | None = None
    # Obra de relevancia
    doi: str | None = None
    venue: str | None = Field(default=None, max_length=500)
    work_type: str | None = None
    issn: str | None = Field(default=None, max_length=20)
    publisher: str | None = Field(default=None, max_length=255)
    volume: str | None = Field(default=None, max_length=20)
    issue: str | None = Field(default=None, max_length=20)
    pages: str | None = Field(default=None, max_length=30)
    # Indicadores que el profesor conoce al registrar a mano; van a product_bibliometrics.
    sjr_quartile: str | None = None
    citations: int | None = Field(default=None, ge=0)
    # Proyecto
    project_code: str | None = Field(default=None, max_length=64)
    project_status: str | None = None
    principal_investigator: str | None = Field(default=None, max_length=255)
    end_year: int | None = None
    funding_type: str | None = None
    funding_entity: str | None = Field(default=None, max_length=255)
    # Formulario de registro de inicio de proyectos (pedido del cliente, migración 0010)
    research_group: str | None = None
    in_network: bool | None = None
    network_description: str | None = Field(default=None, max_length=2000)
    intercultural_approach: bool | None = None
    intercultural_description: str | None = Field(default=None, max_length=2000)
    cine_field: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    members: list[ProjectMember] | None = Field(default=None, max_length=MAX_PROJECT_MEMBERS)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title is required.")
        return value

    @field_validator("authors")
    @classmethod
    def authors_not_blank(cls, value: list[str]) -> list[str]:
        cleaned = [name.strip() for name in value if name and name.strip()]
        if not cleaned:
            raise ValueError("At least one author or participant is required.")
        return cleaned

    @field_validator("year")
    @classmethod
    def year_in_range(cls, value: int) -> int:
        if not MIN_YEAR <= value <= date.today().year + 1:
            raise ValueError(f"Year must be between {MIN_YEAR} and {date.today().year + 1}.")
        return value

    @field_validator("research_line")
    @classmethod
    def research_line_in_catalog(cls, value: str) -> str:
        if value not in RESEARCH_LINES and value != OTHER_RESEARCH_LINE:
            raise ValueError("Research line is not valid.")
        return value

    @field_validator("doi")
    @classmethod
    def doi_in_canonical_form(cls, value: str | None) -> str | None:
        return _canonical_doi(value)

    @field_validator(
        "abstract", "venue", "project_code", "research_line_other", "issn", "publisher", "volume", "issue",
        "pages", "principal_investigator", "funding_entity", "network_description", "intercultural_description",
    )
    @classmethod
    def empty_as_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("research_type")
    @classmethod
    def research_type_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, RESEARCH_TYPES, "Research type")

    @field_validator("affiliation_type")
    @classmethod
    def affiliation_type_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, AFFILIATION_TYPES, "Affiliation type")

    @field_validator("work_type")
    @classmethod
    def work_type_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, WORK_TYPES, "Work type")

    @field_validator("funding_type")
    @classmethod
    def funding_type_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, FUNDING_TYPES, "Funding type")

    @field_validator("research_group")
    @classmethod
    def research_group_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, RESEARCH_GROUPS, "Research group")

    @field_validator("cine_field")
    @classmethod
    def cine_field_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, CINE_FIELDS, "CINE field")

    @field_validator("members")
    @classmethod
    def members_empty_as_none(cls, value: list[ProjectMember] | None) -> list[ProjectMember] | None:
        return value or None

    @field_validator("sjr_quartile")
    @classmethod
    def quartile_in_catalog(cls, value: str | None) -> str | None:
        return _choice(value, QUARTILES, "SJR quartile")

    @field_validator("end_year")
    @classmethod
    def end_year_in_range(cls, value: int | None) -> int | None:
        if value is not None and not MIN_YEAR <= value <= date.today().year + MAX_PROJECT_YEARS_AHEAD:
            raise ValueError(f"End year must be between {MIN_YEAR} and {date.today().year + MAX_PROJECT_YEARS_AHEAD}.")
        return value

    @model_validator(mode="after")
    def other_research_line(self) -> "ProductCreate":
        """«Otra»: se guarda la línea escrita. Si coincide con una oficial, se usa la oficial."""
        self.research_line = resolve_research_line(self.research_line, self.research_line_other)
        self.research_line_other = None
        return self

    @model_validator(mode="after")
    def fields_match_type(self) -> "ProductCreate":
        if self.type == "proyecto":
            if not self.project_code:
                raise ValueError("Project code is required for projects.")
            if self.project_status not in PROJECT_STATUSES:
                raise ValueError("Invalid project status.")
            if self.end_year is not None and self.end_year < self.year:
                raise ValueError("End year cannot be before the start year.")
            self._check_project_format()
            # RU-03 (T-HU07-02): misma forma que usa la verificación de existencia
            self.project_code = normalize_project_code(self.project_code)
            for name in PUBLICATION_ONLY_FIELDS:
                setattr(self, name, None)
        else:
            self.project_code = None
            for name in PROJECT_ONLY_FIELDS:
                setattr(self, name, None)
        return self

    def _check_project_format(self) -> None:
        """Reglas del formulario de inicio de proyectos. Todo es opcional, pero si se indica:

        - asociado a una red o con enfoque intercultural, se describe cómo;
        - la fecha de inicio es del año de inicio y la de fin, del año de fin (si se indicó);
        - la ejecución dura de 6 a 24 meses;
        - el resumen tiene como máximo 200 palabras.
        """
        if self.in_network:
            if not self.network_description:
                raise ValueError("Describe the network the project is associated with.")
        else:
            self.network_description = None
        if self.intercultural_approach:
            if not self.intercultural_description:
                raise ValueError("Describe the project's intercultural approach.")
        else:
            self.intercultural_description = None

        if self.start_date is not None and self.start_date.year != self.year:
            raise ValueError("The start date must be in the start year.")
        if self.end_date is not None:
            if self.end_year is not None and self.end_date.year != self.end_year:
                raise ValueError("The end date must be in the end year.")
            self.end_year = self.end_date.year
            if self.end_year > date.today().year + MAX_PROJECT_YEARS_AHEAD:
                raise ValueError(f"End year must be at most {date.today().year + MAX_PROJECT_YEARS_AHEAD}.")
        if self.start_date is not None and self.end_date is not None:
            if self.end_date < self.start_date:
                raise ValueError("The end date cannot be before the start date.")
            months = duration_months(self.start_date, self.end_date)
            if not MIN_PROJECT_MONTHS <= months <= MAX_PROJECT_MONTHS:
                raise ValueError(
                    f"The project must last between {MIN_PROJECT_MONTHS} and {MAX_PROJECT_MONTHS} months."
                )

        if self.abstract and len(self.abstract.split()) > MAX_PROJECT_ABSTRACT_WORDS:
            raise ValueError(f"The project abstract must have at most {MAX_PROJECT_ABSTRACT_WORDS} words.")

    def product_columns(self) -> dict:
        """Lo que va a la tabla `products` (los indicadores van a `product_bibliometrics`)."""
        return self.model_dump(exclude={"research_line_other", "sjr_quartile", "citations"})


class ResearchLineUpdate(BaseModel):
    """Cambio de la línea de investigación de una obra ya publicada (pedido del cliente).

    Mismas reglas que el registro: una línea oficial o «Otra» con el texto escrito.
    """

    research_line: str
    research_line_other: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def valid_line(self) -> "ResearchLineUpdate":
        self.research_line = resolve_research_line(self.research_line, self.research_line_other)
        self.research_line_other = None
        return self


class ResearchLineEditable(BaseModel):
    """Si la persona con sesión puede cambiar la línea de esa obra publicada."""

    editable: bool
    research_line: str


class OrcidItemImport(BaseModel):
    """Esquema para mapear y validar los datos importados automáticamente desde ORCID (CA34)."""
    external_id: str = Field(..., description="Identificador externo o Put-Code de ORCID")
    title: str = Field(min_length=1, max_length=500)
    authors: list[str] = Field(min_length=1)
    year: int
    research_line: str = "Ciencia de datos"  # Línea por defecto o mapeada
    abstract: Optional[str] = None
    doi: Optional[str] = None
    venue: Optional[str] = Field(default=None, max_length=500)
    type: Literal["publicacion"] = "publicacion"

    @field_validator("doi")
    @classmethod
    def doi_canonical(cls, value: str | None) -> str | None:
        return _canonical_doi(value)

    # D-07: lo importado cumple las mismas reglas de año y línea que el registro manual (ProductCreate).
    @field_validator("year")
    @classmethod
    def year_in_range(cls, value: int) -> int:
        if not MIN_YEAR <= value <= date.today().year + 1:
            raise ValueError(f"Year must be between {MIN_YEAR} and {date.today().year + 1}.")
        return value

    @field_validator("research_line")
    @classmethod
    def research_line_in_catalog(cls, value: str) -> str:
        if value not in RESEARCH_LINES:
            raise ValueError("Research line is not valid.")
        return value


class ReviewDecisionSchema(BaseModel):
    """Esquema para la decisión del consejo de revisión sobre publicaciones pendientes (CA36)."""
    decision: Literal["verificado", "rechazado"] = Field(..., description="Aprobar ('verificado') o rechazar ('rechazado')")
    reason: Optional[str] = Field(None, description="Motivo obligatorio en caso de rechazo (CA23)")

    @model_validator(mode="after")
    def validate_reason_if_rejected(self) -> "ReviewDecisionSchema":
        if self.decision == "rechazado" and (not self.reason or not self.reason.strip()):
            raise ValueError("A reason is required when rejecting a product.")
        return self


class ProductResponse(BaseModel):
    """
    Producto guardado, tal como queda en la base de datos (incluye dueño, estado y trazabilidad HU12).
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    school: str
    status: str
    type: str
    title: str
    authors: list[str]
    year: int
    research_line: str
    research_type: str | None = None
    affiliation_type: str | None = None
    abstract: str | None = None
    doi: str | None = None
    venue: str | None = None
    work_type: str | None = None
    issn: str | None = None
    publisher: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    project_code: str | None = None
    project_status: str | None = None
    principal_investigator: str | None = None
    end_year: int | None = None
    funding_type: str | None = None
    funding_entity: str | None = None
    research_group: str | None = None
    in_network: bool | None = None
    network_description: str | None = None
    intercultural_approach: bool | None = None
    intercultural_description: str | None = None
    cine_field: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    members: list[ProjectMember] | None = None

    # Nuevos campos de trazabilidad (HU12)
    source: str
    external_id: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_reason: str | None = None

    created_at: datetime
    updated_at: datetime


class ProductExistenceResponse(BaseModel):
    """
    Respuesta de GET /api/v1/products/exists - T-HU07-02 (PGPCECMC-60).

    - verifiable=False: no se envió DOI ni código; el registro puede continuar con el
      aviso de verificación no realizada (CA21).
    - exists=True: el identificador ya está registrado (CA20); field dice cuál coincidió.
    - public_product_id: solo si el producto existente es visible públicamente (RU-08),
      para enlazar su detalle sin revelar productos pendientes o rechazados.
    """

    verifiable: bool
    exists: bool
    field: Optional[Literal["doi", "project_code"]] = None
    normalized_identifier: Optional[str] = None
    public_product_id: Optional[str] = None
