# Pydantic models for extracted entities, relationships, wars, resources, evidence, confidence, and source metadata.
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.models import EntityType, RelationshipType, ResourceType


def _check_year_order(
    start: Optional[int],
    end: Optional[int],
    start_name: str,
    end_name: str,
) -> None:
    """End years are inclusive, so an end equal to the start is valid."""
    if start is not None and end is not None and end < start:
        raise ValueError(f"{end_name} must be greater than or equal to {start_name}")


class EntityClaim(BaseModel):
    key: str = Field(min_length=1)
    type: EntityType
    name: str = Field(min_length=1, max_length=200)
    house: Optional[str] = Field(default=None, max_length=200)  # noqa: UP045
    active_from: Optional[int] = None  # noqa: UP045
    active_to: Optional[int] = None  # noqa: UP045

    @model_validator(mode="after")
    def years_in_order(self) -> "EntityClaim":
        _check_year_order(self.active_from, self.active_to, "active_from", "active_to")
        return self


class RelationshipClaim(BaseModel):
    source_key: str = Field(min_length=1)
    target_key: str = Field(min_length=1)
    type: RelationshipType
    strength: Optional[int] = Field(default=None, ge=0, le=100)  # noqa: UP045
    valid_from: Optional[int] = None  # noqa: UP045
    valid_to: Optional[int] = None  # noqa: UP045

    @model_validator(mode="after")
    def years_in_order(self) -> "RelationshipClaim":
        _check_year_order(self.valid_from, self.valid_to, "valid_from", "valid_to")
        return self


class BattleClaim(BaseModel):
    key: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=200)
    valid_from: Optional[int] = None  # noqa: UP045
    valid_to: Optional[int] = None  # noqa: UP045
    victor_key: Optional[str] = None  # noqa: UP045
    side_1_keys: list[str] = Field(default_factory=list)
    side_2_keys: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def years_in_order(self) -> "BattleClaim":
        _check_year_order(self.valid_from, self.valid_to, "valid_from", "valid_to")
        return self


class ResourceClaim(BaseModel):
    key: str = Field(min_length=1)
    owner_key: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    type: ResourceType
    value: str
    strength: Optional[int] = Field(default=None, ge=0, le=100)  # noqa: UP045


class StagingDocument(BaseModel):
    entities: list[EntityClaim]
    relationships: list[RelationshipClaim]
    battles: list[BattleClaim]
    resources: list[ResourceClaim]


class ReviewItem(BaseModel):
    kind: Literal["entity", "relationship", "battle", "resource"]
    record: dict[str, Any]
    reasons: list[str]


class ValidationResult(BaseModel):
    accepted: StagingDocument
    review: list[ReviewItem]