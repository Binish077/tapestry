from __future__ import annotations

import uuid
from typing import Optional, TYPE_CHECKING

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, Table, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship as orm_relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.entity import Entity


battle_side_1_participants = Table(
    "battle_side_1_participants",
    Base.metadata,
    Column(
        "battle_id",
        Uuid(as_uuid=True),
        ForeignKey("battles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "entity_id",
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

battle_side_2_participants = Table(
    "battle_side_2_participants",
    Base.metadata,
    Column(
        "battle_id",
        Uuid(as_uuid=True),
        ForeignKey("battles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "entity_id",
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Battle(Base):
    __tablename__ = "battles"
    __table_args__ = (
        CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
            name="ck_battles_valid_years",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    valid_from: Mapped[Optional[int]] = mapped_column(Integer)
    valid_to: Mapped[Optional[int]] = mapped_column(Integer)
    victor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("entities.id", ondelete="SET NULL")
    )

    side_1_participants: Mapped[list[Entity]] = orm_relationship(
        secondary=battle_side_1_participants,
    )
    side_2_participants: Mapped[list[Entity]] = orm_relationship(
        secondary=battle_side_2_participants,
    )
    victor: Mapped[Optional[Entity]] = orm_relationship(foreign_keys=[victor_id])
