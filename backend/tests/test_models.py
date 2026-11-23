import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import (
    Battle,
    Entity,
    EntityType,
    Relationship,
    RelationshipType,
    Resource,
    ResourceType,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as database_session:
        yield database_session


def test_entity_relationships_and_owned_resources(session):
    parent = Entity(type=EntityType.PERSON, name="Aegon", active_from=27, active_to=37)
    child = Entity(type=EntityType.PERSON, name="Aenys", active_from=7, active_to=42)
    parent.relationships.append(
        Relationship(
            target=child,
            type=RelationshipType.FATHER_OF,
            valid_from=7,
            strength=100,
        )
    )
    parent.resources.append(
        Resource(
            name="dragon",
            type=ResourceType.DRAGON,
            value="Balerion",
            strength=100,
        )
    )
    session.add(parent)
    session.flush()

    assert isinstance(parent.id, uuid.UUID)
    assert isinstance(child.id, uuid.UUID)
    assert isinstance(parent.relationships[0].id, uuid.UUID)
    assert isinstance(parent.resources[0].id, uuid.UUID)
    assert parent.relationships[0].source_id == parent.id
    assert parent.relationships[0].target_id == child.id
    assert parent.resources[0].owner_id == parent.id
    assert parent.relationships[0].target.name == "Aenys"
    assert parent.relationships[0].source.name == "Aegon"
    assert not hasattr(child, "incoming_relationships")
    assert parent.resources[0].owner is parent


def test_relationship_types_are_first_degree_personal_links():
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


@pytest.mark.parametrize(
    "relationship_values",
    [
        {"strength": -1},
        {"strength": 101},
        {"valid_from": 100, "valid_to": 50},
    ],
)
def test_relationship_constraints(session, relationship_values):
    source = Entity(type=EntityType.PERSON, name="Source")
    target = Entity(type=EntityType.PERSON, name="Target")
    values = {
        "type": RelationshipType.SIBLING_OF,
        "strength": 50,
        **relationship_values,
    }
    session.add_all([source, target])
    session.flush()
    session.add(Relationship(source=source, target=target, **values))

    with pytest.raises(IntegrityError):
        session.flush()


def test_battle_has_two_sides_and_a_victor(session):
    blacks = Entity(type=EntityType.PERSON, name="Rhaenyra")
    greens = Entity(type=EntityType.PERSON, name="Aegon II")
    battle = Battle(
        name="Battle of the Gullet",
        valid_from=129,
        valid_to=130,
        side_1_participants=[blacks],
        side_2_participants=[greens],
        victor=blacks,
    )
    session.add(battle)
    session.flush()

    assert isinstance(battle.id, uuid.UUID)
    assert [participant.name for participant in battle.side_1_participants] == ["Rhaenyra"]
    assert [participant.name for participant in battle.side_2_participants] == ["Aegon II"]
    assert battle.victor is blacks
    assert battle.victor_id == blacks.id


def test_battle_rejects_an_end_year_before_its_start(session):
    battle = Battle(name="Rook's Rest", valid_from=130, valid_to=129)
    session.add(battle)

    with pytest.raises(IntegrityError):
        session.flush()