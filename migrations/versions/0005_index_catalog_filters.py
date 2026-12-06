"""index catalogue filters

T-HU06-04 (PGPCECMC-56): optimizar las consultas e índices que usan los filtros del catálogo
(HU06, CA18). La consulta pública con filtros (catalog_service.list_catalog/count_catalog)
filtra por `status = 'verificado'`, por igualdad en tipo, profesor (owner_id) o línea de
investigación, por rango de años, y ordena por (year, created_at, id) descendente.

ix_products_catalog (0004) solo cubre el estado y el orden: con un filtro por tipo, profesor o
línea el motor tenía que recorrer todos los productos verificados para descartar los demás. Cada
índice nuevo empieza por (status, <filtro>) y sigue con el orden del listado, así que la página se
resuelve leyendo solo las filas del filtro y ya ordenadas. Con 30 000 productos en SQLite, la
consulta filtrada (conteo y página) bajó de 22-33 ms a menos de 1 ms.

Como en 0004, las pruebas crean las tablas desde el modelo (app/models/product.py), donde los
índices también se declaran; esta migración los crea en la BD real (MySQL).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-06
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDICES = {
    "ix_products_catalog_type": ["status", "type", "year", "created_at", "id"],
    "ix_products_catalog_owner": ["status", "owner_id", "year", "created_at", "id"],
    "ix_products_catalog_line": ["status", "research_line", "year", "created_at", "id"],
}


def upgrade() -> None:
    for nombre, columnas in INDICES.items():
        op.create_index(nombre, "products", columnas, unique=False)


def downgrade() -> None:
    for nombre in INDICES:
        op.drop_index(nombre, table_name="products")
