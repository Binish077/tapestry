"""add battles

Revision ID: d5e7a2b81c44
Revises: c4d8e1f09a33
Create Date: 2026-11-20 16:47:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5e7a2b81c44"
down_revision: Union[str, None] = "c4d8e1f09a33"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "battles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("valid_from", sa.Integer(), nullable=True),
        sa.Column("valid_to", sa.Integer(), nullable=True),
        sa.Column("victor_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
            name="ck_battles_valid_years",
        ),
        sa.ForeignKeyConstraint(["victor_id"], ["entities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_battles_name"), "battles", ["name"], unique=False)
    op.create_table(
        "battle_side_1_participants",
        sa.Column("battle_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["battle_id"], ["battles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("battle_id", "entity_id"),
    )
    op.create_table(
        "battle_side_2_participants",
        sa.Column("battle_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["battle_id"], ["battles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("battle_id", "entity_id"),
    )


def downgrade() -> None:
    op.drop_table("battle_side_2_participants")
    op.drop_table("battle_side_1_participants")
    op.drop_index(op.f("ix_battles_name"), table_name="battles")
    op.drop_table("battles")
