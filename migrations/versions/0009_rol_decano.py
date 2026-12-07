"""rol «dean» (decano) en users.role

El decano se reconoce por el grupo LDAP_DEAN_GROUP_CN y entra con rol «dean»: además de lo del
profesor, solo él tiene «Comparar docentes». La restricción de valores de `users.role` pasa de
('professor', 'reviewer') a ('professor', 'reviewer', 'dean').

Se usa batch_alter_table para que también funcione en SQLite (recrea la tabla); en MySQL es un
ALTER TABLE normal.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-07
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONSTRAINT = "ck_users_valid_role"


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint(op.f(CONSTRAINT), type_="check")
        batch.create_check_constraint(op.f(CONSTRAINT), "role IN ('professor', 'reviewer', 'dean')")


def downgrade() -> None:
    # Un decano vuelve a ser profesor antes de restringir otra vez los valores.
    op.execute("UPDATE users SET role = 'professor' WHERE role = 'dean'")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint(op.f(CONSTRAINT), type_="check")
        batch.create_check_constraint(op.f(CONSTRAINT), "role IN ('professor', 'reviewer')")
