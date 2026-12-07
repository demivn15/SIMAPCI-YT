"""formato oficial de proyecto y tipo de investigación oficial

Pedido del cliente: el proyecto se registra con los datos del «FORMULARIO Registro inicio
proyectos» de la Dirección de Investigación:
- `research_group`: grupo de investigación UITEY (vacío si no está asociado a ninguno).
- `in_network` y `network_description`: si está asociado a una red y cuál.
- `intercultural_approach` e `intercultural_description`: si tiene enfoque intercultural y cómo.
- `cine_field`: campo detallado según la CINE.
- `start_date` y `end_date`: fechas de inicio y de fin (de 6 a 24 meses).
- `members`: integrantes con su rol e institución (sin cédula ni correo: el detalle es público).

`research_type` pasa a la lista oficial del formulario (aplicada, básica, desarrollo
experimental, innovación tecnológica, formativa). Los valores anteriores que tienen
equivalente se convierten (teórica → básica, desarrollo tecnológico → desarrollo experimental);
los demás quedan vacíos para que el profesor elija el tipo oficial.

Todas las columnas son opcionales, así que los productos que ya existen siguen siendo válidos.
Los valores permitidos se validan en la API (app/schemas/product.py).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_COLUMNS = (
    ("research_group", sa.String(length=255)),
    ("in_network", sa.Boolean()),
    ("network_description", sa.Text()),
    ("intercultural_approach", sa.Boolean()),
    ("intercultural_description", sa.Text()),
    ("cine_field", sa.String(length=100)),
    ("start_date", sa.Date()),
    ("end_date", sa.Date()),
    ("members", sa.JSON()),
)

# Tipo de investigación anterior → oficial. Lo que no está aquí queda vacío.
OLD_TO_OFFICIAL = {"teorica": "basica", "desarrollo_tecnologico": "desarrollo_experimental"}
OFFICIAL = ("aplicada", "basica", "desarrollo_experimental", "innovacion_tecnologica", "formativa")
OLD = ("teorica", "empirica", "revision_sistematica", "desarrollo_tecnologico", "estudio_caso", "mixta")


def _remap_research_type(mapping: dict[str, str], keep: tuple[str, ...]) -> None:
    products = sa.table("products", sa.column("research_type", sa.String))
    for old, new in mapping.items():
        op.execute(products.update().where(products.c.research_type == old).values(research_type=new))
    op.execute(
        products.update()
        .where(products.c.research_type.is_not(None), products.c.research_type.not_in(keep))
        .values(research_type=None)
    )


def upgrade() -> None:
    for name, column_type in NEW_COLUMNS:
        op.add_column("products", sa.Column(name, column_type, nullable=True))
    _remap_research_type(OLD_TO_OFFICIAL, OFFICIAL)


def downgrade() -> None:
    _remap_research_type({new: old for old, new in OLD_TO_OFFICIAL.items()}, OLD)
    for name, _ in reversed(NEW_COLUMNS):
        op.drop_column("products", name)
