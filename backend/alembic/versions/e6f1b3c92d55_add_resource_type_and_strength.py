"""add resource type and strength

Revision ID: e6f1b3c92d55
Revises: d5e7a2b81c44
Create Date: 2026-11-20 16:51:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e6f1b3c92d55"
down_revision: Union[str, None] = "d5e7a2b81c44"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

resource_type = sa.Enum(
    "soldiers",
    "gold",
    "dragon",
    "food",
    name="resource_type",
    native_enum=False,
    create_constraint=True,
)


def upgrade() -> None:
    op.add_column("resources", sa.Column("type", resource_type, nullable=True))
    op.add_column("resources", sa.Column("strength", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE resources
        SET type = CASE WHEN name = 'dragon' THEN 'dragon' ELSE 'soldiers' END,
            strength = 100
        WHERE type IS NULL OR strength IS NULL
        """
    )
    op.alter_column("resources", "type", nullable=False)
    op.alter_column("resources", "strength", nullable=False)
    op.create_index(op.f("ix_resources_type"), "resources", ["type"], unique=False)
    op.create_check_constraint(
        "ck_resources_strength_range",
        "resources",
        "strength >= 0 AND strength <= 100",
    )


def downgrade() -> None:
    op.drop_constraint("ck_resources_strength_range", "resources", type_="check")
    op.drop_index(op.f("ix_resources_type"), table_name="resources")
    op.drop_column("resources", "strength")
    op.drop_column("resources", "type")
