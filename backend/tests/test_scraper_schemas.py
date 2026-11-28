import pytest
from pydantic import ValidationError

from app.models import EntityType, RelationshipType, ResourceType
from app.scraper.schemas import BattleClaim, EntityClaim, RelationshipClaim, ResourceClaim


def test_claim_enums_match_the_stored_types():
    assert {entity_type.value for entity_type in EntityType} == {"person", "place"}
    assert {relationship_type.value for relationship_type in RelationshipType} == {
        "child_of",
        "mother_of",
        "father_of",
        "husband_of",
        "wife_of",
        "lover_of",
        "sibling_of",
        "ally_of",
        "enemy_of",
        "living_in",
        "owner_of",
    }
    assert {resource_type.value for resource_type in ResourceType} == {
        "soldiers",
        "gold",
        "dragon",
        "food",
    }

    entity = EntityClaim.model_validate(
        {"type": "person", "name": "Viserys I Targaryen", "active_from": 77, "active_to": 129}
    )
    relationship = RelationshipClaim.model_validate(
        {
            "source_key": ["Viserys I Targaryen", 77],
            "target_key": ["Rhaenyra Targaryen", 97],
            "type": "father_of",
            "strength": 95,
        }
    )
    resource = ResourceClaim.model_validate(
        {
            "key": "syrax",
            "owner_key": ["Rhaenyra Targaryen", 97],
            "name": "Syrax",
            "type": "dragon",
            "value": "one dragon",
            "strength": 90,
        }
    )

    assert entity.type is EntityType.PERSON
    assert relationship.type is RelationshipType.FATHER_OF
    assert resource.type is ResourceType.DRAGON


def test_entity_key_is_the_name_and_birth_year():
    earlier = EntityClaim.model_validate(
        {"type": "person", "name": "Rhaenys Targaryen", "active_from": -26, "active_to": 10}
    )
    later = EntityClaim.model_validate(
        {"type": "person", "name": "Rhaenys Targaryen", "active_from": 74, "active_to": 129}
    )
    unknown = EntityClaim.model_validate({"type": "place", "name": "King's Landing"})

    assert earlier.key == ("Rhaenys Targaryen", -26)
    assert later.key == ("Rhaenys Targaryen", 74)
    assert earlier.key != later.key
    assert unknown.key == ("King's Landing", None)


def test_entity_references_accept_a_name_and_birth_year_pair():
    relationship = RelationshipClaim.model_validate(
        {
            "source_key": ["Viserys I Targaryen", 77],
            "target_key": ["Rhaenyra Targaryen", None],
            "type": "father_of",
            "strength": 95,
        }
    )

    assert relationship.source_key == ("Viserys I Targaryen", 77)
    assert relationship.target_key == ("Rhaenyra Targaryen", None)


def test_a_string_slug_is_not_an_entity_key():
    with pytest.raises(ValidationError):
        RelationshipClaim.model_validate(
            {
                "source_key": "rhaenys-conquest",
                "target_key": ["Rhaenys Targaryen", -26],
                "type": "sibling_of",
                "strength": 40,
            }
        )


def test_an_entity_key_rejects_an_empty_name():
    with pytest.raises(ValidationError):
        RelationshipClaim.model_validate(
            {
                "source_key": ["", 77],
                "target_key": ["Rhaenyra Targaryen", 97],
                "type": "father_of",
                "strength": 95,
            }
        )


def test_an_inclusive_year_span_is_valid():
    entity = EntityClaim.model_validate(
        {"type": "person", "name": "Viserys I Targaryen", "active_from": 129, "active_to": 129}
    )
    relationship = RelationshipClaim.model_validate(
        {
            "source_key": ["Viserys I Targaryen", 77],
            "target_key": ["Rhaenyra Targaryen", 97],
            "type": "father_of",
            "strength": 95,
            "valid_from": 97,
            "valid_to": 97,
        }
    )

    assert entity.active_from == entity.active_to == 129
    assert relationship.valid_from == relationship.valid_to == 97


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (
            EntityClaim,
            {"type": "person", "name": "Viserys I Targaryen", "active_from": 130, "active_to": 129},
        ),
        (
            RelationshipClaim,
            {
                "source_key": ["Viserys I Targaryen", 77],
                "target_key": ["Rhaenyra Targaryen", 97],
                "type": "father_of",
                "strength": 95,
                "valid_from": 130,
                "valid_to": 129,
            },
        ),
        (
            BattleClaim,
            {"key": "rooks-rest", "name": "Rook's Rest", "valid_from": 130, "valid_to": 129},
        ),
    ],
)
def test_rejects_an_end_year_before_its_start(model, payload):
    with pytest.raises(ValidationError):
        model.model_validate(payload)


@pytest.mark.parametrize("strength", [-1, 101])
def test_rejects_strength_outside_zero_to_one_hundred(strength):
    with pytest.raises(ValidationError):
        RelationshipClaim.model_validate(
            {
                "source_key": ["Viserys I Targaryen", 77],
                "target_key": ["Rhaenyra Targaryen", 97],
                "type": "father_of",
                "strength": strength,
            }
        )
    with pytest.raises(ValidationError):
        ResourceClaim.model_validate(
            {
                "key": "syrax",
                "owner_key": ["Rhaenyra Targaryen", 97],
                "name": "Syrax",
                "type": "dragon",
                "value": "one dragon",
                "strength": strength,
            }
        )


def test_missing_strength_and_empty_optional_details_still_parse():
    relationship = RelationshipClaim.model_validate(
        {
            "source_key": ["Viserys I Targaryen", 77],
            "target_key": ["Rhaenyra Targaryen", 97],
            "type": "father_of",
        }
    )
    resource = ResourceClaim.model_validate(
        {
            "key": "syrax",
            "owner_key": ["Rhaenyra Targaryen", 97],
            "name": "Syrax",
            "type": "dragon",
            "value": "",
        }
    )
    battle = BattleClaim.model_validate({"key": "rooks-rest", "name": "Rook's Rest"})

    assert relationship.strength is None
    assert resource.strength is None
    assert resource.value == ""
    assert battle.side_1_keys == []
    assert battle.side_2_keys == []
    assert battle.victor_key is None
