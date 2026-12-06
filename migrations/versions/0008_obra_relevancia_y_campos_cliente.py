"""campos pedidos por el cliente: obra de relevancia, tipo de investigación, afiliación y proyecto

Cambios pedidos en la revisión con el profesor:
- Obra de relevancia (antes «publicación»): `work_type` (artículo, artículo de revisión,
  capítulo de libro, proceedings, libro, editorial) y los datos de la edición (`issn`,
  `publisher`, `volume`, `issue`, `pages`).
- `research_type` (teórica, empírica, revisión sistemática, desarrollo tecnológico, estudio de
  caso, mixta) y `affiliation_type` (solo Yachay, Yachay y otra institución, otra institución,
  no verificable), para obras y proyectos.
- Formato de proyecto: `principal_investigator`, `end_year`, `funding_type` y `funding_entity`.

La línea de investigación «Otra» no necesita columna: el texto escrito se guarda en
`research_line`, que ya admite 255 caracteres.

Todas las columnas son opcionales, así que los productos que ya existen siguen siendo válidos.
Los valores permitidos se validan en la API (app/schemas/product.py).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_COLUMNS = (
    ("research_type", sa.String(length=30)),
    ("affiliation_type", sa.String(length=30)),
    ("work_type", sa.String(length=30)),
    ("issn", sa.String(length=20)),
    ("publisher", sa.String(length=255)),
    ("volume", sa.String(length=20)),
    ("issue", sa.String(length=20)),
    ("pages", sa.String(length=30)),
    ("principal_investigator", sa.String(length=255)),
    ("end_year", sa.Integer()),
    ("funding_type", sa.String(length=20)),
    ("funding_entity", sa.String(length=255)),
)


def upgrade() -> None:
    for name, column_type in NEW_COLUMNS:
        op.add_column("products", sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    for name, _ in reversed(NEW_COLUMNS):
        op.drop_column("products", name)
