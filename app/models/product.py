"""
File: product.py
Description: SQLAlchemy model for scientific products (publications or projects) 
supporting manual submission, ORCID imports, and council review tracking (T-HU03-05, T-HU12-02, T-HU12-03).
"""

import uuid
from datetime import date, datetime

from app.db.base import Base
from sqlalchemy import JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

# Catálogos de los campos pedidos por el cliente (migración 0008). Se validan en la API
# (app/schemas/product.py); las etiquetas en español viven en el frontend (constants/products.js).
# Subtipo de una «obra de relevancia» (type='publicacion'): artículo, capítulo de libro, proceedings…
WORK_TYPES = ("articulo", "articulo_revision", "capitulo_libro", "proceedings", "libro", "editorial")
# Tipo de investigación: lista oficial del formulario de proyectos de la Dirección de
# Investigación (migración 0010), para obras y proyectos.
RESEARCH_TYPES = ("aplicada", "basica", "desarrollo_experimental", "innovacion_tecnologica", "formativa")
# Afiliación de la obra respecto de Yachay Tech.
AFFILIATION_TYPES = ("solo_yachay", "yachay_y_otra", "otra_institucion", "no_verificable")
YACHAY_AFFILIATION_TYPES = ("solo_yachay", "yachay_y_otra")
# Financiamiento de un proyecto.
FUNDING_TYPES = ("interno", "externo", "cooperacion", "sin_financiamiento")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("type IN ('publicacion', 'proyecto')", name="valid_type"),
        CheckConstraint("status IN ('cargado', 'verificado', 'rechazado')", name="valid_status"),
        CheckConstraint("source IN ('manual', 'orcid')", name="valid_source"),
        # Evita importar exactamente el mismo registro externo de ORCID dos veces para el mismo profesor (CA37)
        UniqueConstraint("owner_id", "source", "external_id", name="uq_owner_source_external_id"),
        # Optimización de las consultas de lectura del catálogo consolidado (T-HU05-04, PGPCECMC-50, CA15).
        # La consulta pública filtra por `status = 'verificado'` y ordena por (year, created_at, id)
        # descendente (ver catalog_service.list_catalog/count_catalog). Un índice compuesto con esas
        # columnas, en ese orden, deja que el motor resuelva filtro y orden sin recorrer ni ordenar la
        # tabla entera, para cumplir el tiempo de RNF02 a medida que el catálogo crece (RNF05).
        Index("ix_products_catalog", "status", "year", "created_at", "id"),
        # Índices de los filtros del catálogo (T-HU06-04, PGPCECMC-56, CA18). Cada filtro por igualdad
        # de HU06 (tipo, profesor, línea) tiene uno que empieza por (status, <filtro>) y sigue con el
        # orden del listado, así que el motor encuentra las filas del filtro y las entrega ya
        # ordenadas, sin recorrer el catálogo completo. El periodo usa ix_products_catalog (o el del
        # filtro con el que se combine), porque `year` ya va a continuación. La búsqueda de texto
        # (`q`, LIKE sobre varias columnas) no puede usar un índice B-tree.
        Index("ix_products_catalog_type", "status", "type", "year", "created_at", "id"),
        Index("ix_products_catalog_owner", "status", "owner_id", "year", "created_at", "id"),
        Index("ix_products_catalog_line", "status", "research_line", "year", "created_at", "id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    school: Mapped[str] = mapped_column(String(20), nullable=False, index=True)

    type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    authors: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    # Una línea oficial de la ECMC o, si el profesor eligió «Otra», el texto que escribió.
    research_line: Mapped[str] = mapped_column(String(255), nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Comunes a obras y proyectos (0008); opcionales porque lo importado no siempre los trae.
    research_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    affiliation_type: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Publications only fields (obra de relevancia)
    # Único (los NULL no cuentan): un mismo DOI no puede registrarse dos veces (409)
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True, index=True)
    venue: Mapped[str | None] = mapped_column(String(500), nullable=True)
    work_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    issn: Mapped[str | None] = mapped_column(String(20), nullable=True)
    publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    volume: Mapped[str | None] = mapped_column(String(20), nullable=True)
    issue: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pages: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Projects only fields
    project_code: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    project_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    principal_investigator: Mapped[str | None] = mapped_column(String(255), nullable=True)
    end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    funding_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    funding_entity: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Formulario de registro de inicio de proyectos (0010). Listas en app/models/project_format.py.
    research_group: Mapped[str | None] = mapped_column(String(255), nullable=True)
    in_network: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    network_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    intercultural_approach: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    intercultural_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    cine_field: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Integrantes con su rol: [{"name", "role", "institution"}]. Sin cédula ni correo, porque el
    # detalle del proyecto es público.
    members: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)

    # Estado del flujo de consolidación (CA34, CA35, CA36)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="cargado", server_default="cargado")

    # Trazabilidad de origen: 'manual' (enviado por profesor) o 'orcid' (importación automática)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual", server_default="manual", index=True)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    # Auditoría de decisiones del consejo de revisión (CA36, CA38)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
