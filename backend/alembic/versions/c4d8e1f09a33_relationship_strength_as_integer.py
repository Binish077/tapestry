"""store relationship strength as an integer from 0 to 100

Revision ID: c4d8e1f09a33
Revises: 9b1c4e2a7d60
Create Date: 2026-11-20 16:40:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4d8e1f09a33"
down_revision: Union[str, None] = "9b1c4e2a7d60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_relationships_strength_range", "relationships", type_="check")
    op.execute("UPDATE relationships SET strength = ROUND(strength * 100)")
    op.alter_column(
        "relationships",
        "strength",
        existing_type=sa.Float(),
        type_=sa.Integer(),
        postgresql_using="strength::integer",
        existing_nullable=False,
        nullable=False,
    )
    op.create_check_constraint(
        "ck_relationships_strength_range",
        "relationships",
        "strength >= 0 AND strength <= 100",
    )


def downgrade() -> None:
    op.drop_constraint("ck_relationships_strength_range", "relationships", type_="check")
    op.alter_column(
        "relationships",
        "strength",
        existing_type=sa.Integer(),
        type_=sa.Float(),
        postgresql_using="strength::double precision",
        existing_nullable=False,
        nullable=False,
    )
    op.execute("UPDATE relationships SET strength = strength / 100.0")
    op.create_check_constraint(
        "ck_relationships_strength_range",
        "relationships",
        "strength >= 0 AND strength <= 1",
    )
