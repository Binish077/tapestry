"""use uuid primary keys

Revision ID: 9b1c4e2a7d60
Revises: f2f3d26e85dc
Create Date: 2026-11-11 15:30:00.000000
"""
from typing import Sequence, Union
import json
import uuid

from alembic import op
import sqlalchemy as sa

from app.seed import SEED_FILE, entity_id_for_seed_key


revision: str = "9b1c4e2a7d60"
down_revision: Union[str, None] = "f2f3d26e85dc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _constraint_names(connection, table_name: str, constraint_type: str) -> list[str]:
    return list(
        connection.execute(
            sa.text(
                """
                SELECT con.conname
                FROM pg_constraint AS con
                JOIN pg_class AS rel ON rel.oid = con.conrelid
                JOIN pg_namespace AS nsp ON nsp.oid = rel.relnamespace
                WHERE rel.relname = :table_name
                  AND con.contype = :constraint_type
                  AND nsp.nspname = current_schema()
                """
            ),
            {"table_name": table_name, "constraint_type": constraint_type},
        ).scalars()
    )


def _drop_indexes_on_columns(connection, table_name: str, column_names: list[str]) -> None:
    index_names = connection.execute(
        sa.text(
            """
            SELECT DISTINCT indexrel.relname
            FROM pg_index AS idx
            JOIN pg_class AS rel ON rel.oid = idx.indrelid
            JOIN pg_class AS indexrel ON indexrel.oid = idx.indexrelid
            JOIN pg_attribute AS attr
              ON attr.attrelid = rel.oid
             AND attr.attnum = ANY(idx.indkey)
            JOIN pg_namespace AS nsp ON nsp.oid = rel.relnamespace
            WHERE rel.relname = :table_name
              AND nsp.nspname = current_schema()
              AND NOT idx.indisprimary
              AND attr.attname = ANY(:column_names)
            """
        ),
        {"table_name": table_name, "column_names": column_names},
    ).scalars()
    for index_name in index_names:
        op.drop_index(index_name, table_name=table_name)


def _assign_random_uuids(connection, table_name: str) -> None:
    old_ids = connection.execute(sa.text(f"SELECT id FROM {table_name}")).scalars()
    for old_id in old_ids:
        connection.execute(
            sa.text(f"UPDATE {table_name} SET uuid_id = :uuid_id WHERE id = :id"),
            {"uuid_id": uuid.uuid4(), "id": old_id},
        )


def _assign_entity_uuids(connection) -> None:
    seed_entities = json.loads(SEED_FILE.read_text(encoding="utf-8"))["entities"]
    used_ids: set[uuid.UUID] = set()
    rows = connection.execute(
        sa.text("SELECT id, type, name, active_from, active_to FROM entities")
    ).mappings()
    for row in rows:
        matches = [
            entity
            for entity in seed_entities
            if entity["type"] == row["type"]
            and entity["name"] == row["name"]
            and entity["active_from"] == row["active_from"]
            and entity["active_to"] == row["active_to"]
        ]
        entity_id = uuid.uuid4()
        if len(matches) == 1:
            candidate = entity_id_for_seed_key(matches[0]["key"])
            if candidate not in used_ids:
                entity_id = candidate
        used_ids.add(entity_id)
        connection.execute(
            sa.text("UPDATE entities SET uuid_id = :uuid_id WHERE id = :id"),
            {"uuid_id": entity_id, "id": row["id"]},
        )


def _copy_foreign_keys(connection, table_name: str, column_name: str, uuid_column: str) -> None:
    connection.execute(
        sa.text(
            f"""
            UPDATE {table_name} AS child
            SET {uuid_column} = parent.uuid_id
            FROM entities AS parent
            WHERE child.{column_name} = parent.id
            """
        )
    )


def _replace_primary_key(connection, table_name: str) -> None:
    for constraint_name in _constraint_names(connection, table_name, "p"):
        op.drop_constraint(constraint_name, table_name, type_="primary")
    op.drop_column(table_name, "id")
    op.alter_column(table_name, "uuid_id", new_column_name="id", nullable=False)
    op.create_primary_key(f"{table_name}_pkey", table_name, ["id"])


def upgrade() -> None:
    connection = op.get_bind()

    op.add_column("entities", sa.Column("uuid_id", sa.Uuid(), nullable=True))
    op.add_column("relationships", sa.Column("uuid_id", sa.Uuid(), nullable=True))
    op.add_column("relationships", sa.Column("source_uuid", sa.Uuid(), nullable=True))
    op.add_column("relationships", sa.Column("target_uuid", sa.Uuid(), nullable=True))
    op.add_column("resources", sa.Column("uuid_id", sa.Uuid(), nullable=True))
    op.add_column("resources", sa.Column("owner_uuid", sa.Uuid(), nullable=True))

    _assign_entity_uuids(connection)
    _assign_random_uuids(connection, "relationships")
    _assign_random_uuids(connection, "resources")
    _copy_foreign_keys(connection, "relationships", "source_id", "source_uuid")
    _copy_foreign_keys(connection, "relationships", "target_id", "target_uuid")
    _copy_foreign_keys(connection, "resources", "owner_id", "owner_uuid")

    op.alter_column("entities", "uuid_id", nullable=False)
    op.alter_column("relationships", "uuid_id", nullable=False)
    op.alter_column("relationships", "source_uuid", nullable=False)
    op.alter_column("relationships", "target_uuid", nullable=False)
    op.alter_column("resources", "uuid_id", nullable=False)
    op.alter_column("resources", "owner_uuid", nullable=False)

    for constraint_name in _constraint_names(connection, "relationships", "f"):
        op.drop_constraint(constraint_name, "relationships", type_="foreignkey")
    for constraint_name in _constraint_names(connection, "resources", "f"):
        op.drop_constraint(constraint_name, "resources", type_="foreignkey")

    _drop_indexes_on_columns(connection, "relationships", ["source_id", "target_id"])
    _drop_indexes_on_columns(connection, "resources", ["owner_id"])

    op.drop_column("relationships", "source_id")
    op.drop_column("relationships", "target_id")
    op.alter_column("relationships", "source_uuid", new_column_name="source_id")
    op.alter_column("relationships", "target_uuid", new_column_name="target_id")

    op.drop_column("resources", "owner_id")
    op.alter_column("resources", "owner_uuid", new_column_name="owner_id")

    _replace_primary_key(connection, "resources")
    _replace_primary_key(connection, "relationships")
    _replace_primary_key(connection, "entities")

    op.create_foreign_key(
        "relationships_source_id_fkey",
        "relationships",
        "entities",
        ["source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "relationships_target_id_fkey",
        "relationships",
        "entities",
        ["target_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "resources_owner_id_fkey",
        "resources",
        "entities",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_relationships_source_type", "relationships", ["source_id", "type"])
    op.create_index("ix_relationships_target_type", "relationships", ["target_id", "type"])
    op.create_index("ix_resources_owner_id", "resources", ["owner_id"])


def _assign_serial_ids(connection, table_name: str) -> None:
    connection.execute(
        sa.text(
            f"""
            UPDATE {table_name}
            SET int_id = numbered.new_id
            FROM (
                SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS new_id
                FROM {table_name}
            ) AS numbered
            WHERE {table_name}.id = numbered.id
            """
        )
    )


def downgrade() -> None:
    connection = op.get_bind()

    op.add_column("entities", sa.Column("int_id", sa.Integer(), nullable=True))
    op.add_column("relationships", sa.Column("int_id", sa.Integer(), nullable=True))
    op.add_column("relationships", sa.Column("source_int", sa.Integer(), nullable=True))
    op.add_column("relationships", sa.Column("target_int", sa.Integer(), nullable=True))
    op.add_column("resources", sa.Column("int_id", sa.Integer(), nullable=True))
    op.add_column("resources", sa.Column("owner_int", sa.Integer(), nullable=True))

    _assign_serial_ids(connection, "entities")
    _assign_serial_ids(connection, "relationships")
    _assign_serial_ids(connection, "resources")
    connection.execute(
        sa.text(
            """
            UPDATE relationships AS child
            SET source_int = parent.int_id
            FROM entities AS parent
            WHERE child.source_id = parent.id
            """
        )
    )
    connection.execute(
        sa.text(
            """
            UPDATE relationships AS child
            SET target_int = parent.int_id
            FROM entities AS parent
            WHERE child.target_id = parent.id
            """
        )
    )
    connection.execute(
        sa.text(
            """
            UPDATE resources AS child
            SET owner_int = parent.int_id
            FROM entities AS parent
            WHERE child.owner_id = parent.id
            """
        )
    )

    for constraint_name in _constraint_names(connection, "relationships", "f"):
        op.drop_constraint(constraint_name, "relationships", type_="foreignkey")
    for constraint_name in _constraint_names(connection, "resources", "f"):
        op.drop_constraint(constraint_name, "resources", type_="foreignkey")

    _drop_indexes_on_columns(connection, "relationships", ["source_id", "target_id"])
    _drop_indexes_on_columns(connection, "resources", ["owner_id"])

    op.drop_column("relationships", "source_id")
    op.drop_column("relationships", "target_id")
    op.alter_column("relationships", "source_int", new_column_name="source_id", nullable=False)
    op.alter_column("relationships", "target_int", new_column_name="target_id", nullable=False)

    op.drop_column("resources", "owner_id")
    op.alter_column("resources", "owner_int", new_column_name="owner_id", nullable=False)

    for table_name in ("resources", "relationships", "entities"):
        for constraint_name in _constraint_names(connection, table_name, "p"):
            op.drop_constraint(constraint_name, table_name, type_="primary")
        op.drop_column(table_name, "id")
        op.alter_column(table_name, "int_id", new_column_name="id", nullable=False)
        op.create_primary_key(f"{table_name}_pkey", table_name, ["id"])

    op.create_foreign_key(
        "relationships_source_id_fkey",
        "relationships",
        "entities",
        ["source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "relationships_target_id_fkey",
        "relationships",
        "entities",
        ["target_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "resources_owner_id_fkey",
        "resources",
        "entities",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_relationships_source_type", "relationships", ["source_id", "type"])
    op.create_index("ix_relationships_target_type", "relationships", ["target_id", "type"])
    op.create_index("ix_resources_owner_id", "resources", ["owner_id"])
