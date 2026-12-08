"""
File: catalog.py
Description: Esquemas del catálogo consolidado - T-HU12-04 (PGPCECMC-97). Criterios CA34 y CA36.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.product import ProjectMember


class CatalogProductResponse(BaseModel):
    """Un producto del catálogo consolidado, tal como puede verse desde fuera.

    Deliberadamente NO lleva los datos internos que sí tiene ProductResponse: ni el dueño
    (`owner_id`), ni quién revisó, ni cuándo, ni el motivo de la decisión. El catálogo es la
    cara pública de la producción (HU05), así que expone la obra, no el expediente de su
    revisión; un motivo de rechazo, en particular, es información entre el Comité y el autor.

    `status` siempre vale «verificado»: todo lo que sale por aquí está en el catálogo. Se
    incluye para que la respuesta se explique sola cuando se mezcla con otras consultas.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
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
    # Obra de relevancia: subtipo y datos de la edición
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
    # Formulario de inicio de proyectos (0010)
    research_group: str | None = None
    in_network: bool | None = None
    network_description: str | None = None
    intercultural_approach: bool | None = None
    intercultural_description: str | None = None
    cine_field: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    members: list[ProjectMember] | None = None
    # Trazabilidad de HU12: de dónde salió la obra consolidada ('manual' revisada u 'orcid').
    source: str
    created_at: datetime


class CatalogListResponse(BaseModel):
    """Página del catálogo consolidado.

    - `total`: cuántos productos verificados hay, para paginar y para mostrar el tamaño de la
      producción sin recorrerla entera.
    - `items`: la página pedida, de la producción más reciente a la más antigua.
    """

    total: int
    items: list[CatalogProductResponse]


class CatalogYearRangeResponse(BaseModel):
    """Primer y último año con producción publicada, para el selector de periodo (HU06, D-17).

    Ambos valen None si el catálogo está vacío.
    """

    year_min: int | None
    year_max: int | None


class CatalogProfessorResponse(BaseModel):
    """Identificador y nombre público de un profesor con producción publicada."""

    id: str
    full_name: str
