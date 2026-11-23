# validate ranges, IDs, dates, enums, evidence presence, quote support, and references between records; return accepted and review-needed claims.
from typing import Optional, TypeVar

from pydantic import BaseModel, ValidationError

from app.scraper.schemas import (
    BattleClaim,
    EntityClaim,
    RelationshipClaim,
    ResourceClaim,
    ReviewItem,
    StagingDocument,
    ValidationResult,
)

ClaimT = TypeVar("ClaimT", EntityClaim, RelationshipClaim, BattleClaim, ResourceClaim)


def validate_claims(
    entities: list[dict],
    relationships: list[dict],
    battles: list[dict],
    resources: list[dict],
) -> ValidationResult:
    """Split one batch of raw claims into accepted records and review items."""
    review: list[ReviewItem] = []

    parsed_entities = _parse("entity", entities, EntityClaim, review)
    accepted_entities = _unique("entity", parsed_entities, lambda claim: claim.key, review)
    entity_keys = {claim.key for claim in accepted_entities}

    parsed_relationships = _parse("relationship", relationships, RelationshipClaim, review)
    unique_relationships = _unique(
        "relationship",
        parsed_relationships,
        _relationship_identity,
        review,
    )
    accepted_relationships = [
        claim
        for claim in unique_relationships
        if _keep(claim, _relationship_reasons(claim, entity_keys), "relationship", review)
    ]

    parsed_battles = _parse("battle", battles, BattleClaim, review)
    unique_battles = _unique("battle", parsed_battles, lambda claim: claim.key, review)
    accepted_battles = [
        claim
        for claim in unique_battles
        if _keep(claim, _battle_reasons(claim, entity_keys), "battle", review)
    ]

    parsed_resources = _parse("resource", resources, ResourceClaim, review)
    unique_resources = _unique("resource", parsed_resources, lambda claim: claim.key, review)
    accepted_resources = [
        claim
        for claim in unique_resources
        if _keep(claim, _resource_reasons(claim, entity_keys), "resource", review)
    ]

    review.sort(key=_review_sort_key)
    return ValidationResult(
        accepted=StagingDocument(
            entities=sorted(accepted_entities, key=_entity_sort_key),
            relationships=sorted(accepted_relationships, key=_relationship_sort_key),
            battles=sorted(accepted_battles, key=lambda claim: claim.key),
            resources=sorted(accepted_resources, key=lambda claim: claim.key),
        ),
        review=review,
    )


def _parse(
    kind: str,
    rows: list[dict],
    model: type[ClaimT],
    review: list[ReviewItem],
) -> list[tuple[dict, ClaimT]]:
    parsed: list[tuple[dict, ClaimT]] = []
    for raw in rows:
        if not isinstance(raw, dict):
            review.append(ReviewItem(kind=kind, record={"value": raw}, reasons=["invalid"]))
            continue
        try:
            parsed.append((raw, model.model_validate(raw)))
        except ValidationError:
            review.append(ReviewItem(kind=kind, record=raw, reasons=["invalid"]))
    return parsed


def _unique(
    kind: str,
    parsed: list[tuple[dict, ClaimT]],
    identity,
    review: list[ReviewItem],
) -> list[ClaimT]:
    groups: dict[object, list[tuple[dict, ClaimT]]] = {}
    for raw, claim in parsed:
        groups.setdefault(identity(claim), []).append((raw, claim))

    accepted: list[ClaimT] = []
    for items in groups.values():
        payloads = [claim.model_dump() for _, claim in items]
        if len(items) > 1 and any(payload != payloads[0] for payload in payloads):
            for raw, _ in items:
                review.append(ReviewItem(kind=kind, record=raw, reasons=["duplicate_key"]))
            continue
        accepted.append(items[0][1])
    return accepted


def _keep(claim: BaseModel, reasons: list[str], kind: str, review: list[ReviewItem]) -> bool:
    if not reasons:
        return True
    review.append(ReviewItem(kind=kind, record=claim.model_dump(), reasons=reasons))
    return False


def _year_order(year: Optional[int]) -> tuple[int, int]:
    """Unknown years sort after known years, and known years stay numeric."""
    if year is None:
        return (1, 0)
    return (0, year)


def _entity_sort_key(claim: EntityClaim) -> tuple[str, int, int]:
    name, birth_year = claim.key
    missing, value = _year_order(birth_year)
    return (name, missing, value)


def _relationship_identity(
    claim: RelationshipClaim,
) -> tuple[tuple[str, Optional[int]], tuple[str, Optional[int]], str, Optional[int], Optional[int]]:
    return (claim.source_key, claim.target_key, claim.type.value, claim.valid_from, claim.valid_to)


def _relationship_sort_key(
    claim: RelationshipClaim,
) -> tuple[str, int, int, str, int, int, str, int, int, int, int]:
    source_name, source_year = claim.source_key
    target_name, target_year = claim.target_key
    source_missing, source_value = _year_order(source_year)
    target_missing, target_value = _year_order(target_year)
    from_missing, from_value = _year_order(claim.valid_from)
    to_missing, to_value = _year_order(claim.valid_to)
    return (
        source_name,
        source_missing,
        source_value,
        target_name,
        target_missing,
        target_value,
        claim.type.value,
        from_missing,
        from_value,
        to_missing,
        to_value,
    )


def _relationship_reasons(
    claim: RelationshipClaim,
    entity_keys: set[tuple[str, Optional[int]]],
) -> list[str]:
    reasons: list[str] = []
    if claim.strength is None:
        reasons.append("strength_missing")
    if claim.source_key == claim.target_key:
        reasons.append("self_reference")
    if claim.source_key not in entity_keys or claim.target_key not in entity_keys:
        reasons.append("unknown_entity")
    return reasons


def _battle_reasons(
    claim: BattleClaim,
    entity_keys: set[tuple[str, Optional[int]]],
) -> list[str]:
    reasons: list[str] = []
    if not claim.side_1_keys or not claim.side_2_keys:
        reasons.append("empty_side")
    participants = claim.side_1_keys + claim.side_2_keys
    if any(key not in entity_keys for key in participants):
        reasons.append("unknown_entity")
    on_either_side = set(participants)
    if claim.victor_key is not None and claim.victor_key not in on_either_side:
        reasons.append("victor_not_on_side")
    return reasons


def _resource_reasons(
    claim: ResourceClaim,
    entity_keys: set[tuple[str, Optional[int]]],
) -> list[str]:
    reasons: list[str] = []
    if claim.strength is None:
        reasons.append("strength_missing")
    if claim.value == "":
        reasons.append("value_missing")
    if claim.owner_key not in entity_keys:
        reasons.append("unknown_entity")
    return reasons


def _review_sort_key(item: ReviewItem) -> tuple[str, str, str]:
    record = item.record
    if item.kind == "entity":
        label = f"{record.get('name')}|{record.get('active_from')}"
    elif "source_key" in record:
        label = f"{record.get('source_key')}->{record.get('target_key')}:{record.get('type')}"
    elif "key" in record:
        label = str(record["key"])
    else:
        label = str(record.get("name", record.get("value", "")))
    return (item.kind, label, ",".join(item.reasons))