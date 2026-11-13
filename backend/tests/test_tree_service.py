import uuid

from app.models import Relationship, RelationshipType

HUSBAND = uuid.UUID("00000000-0000-4000-8000-000000000010")
WIFE = uuid.UUID("00000000-0000-4000-8000-000000000020")
HUSBAND_REL = uuid.UUID("00000000-0000-4000-8000-000000000011")
WIFE_REL = uuid.UUID("00000000-0000-4000-8000-000000000012")
CHILD_REL = uuid.UUID("00000000-0000-4000-8000-000000000013")
PARENT = uuid.UUID("00000000-0000-4000-8000-000000000001")
CHILD = uuid.UUID("00000000-0000-4000-8000-000000000004")
FATHER_REL = uuid.UUID("00000000-0000-4000-8000-000000000021")
CHILD_OF_REL = uuid.UUID("00000000-0000-4000-8000-000000000022")
ONE_SIDED_REL = uuid.UUID("00000000-0000-4000-8000-000000000014")
from app.schemas.tree import TreeEdgeType
from app.services.relationship_normalizer import normalize_relationships


def test_reciprocal_spouse_relationships_become_one_marriage_edge():
    relationships = [
        Relationship(
            id=WIFE_REL,
            source_id=WIFE,
            target_id=HUSBAND,
            type=RelationshipType.WIFE_OF,
            valid_from=120,
            valid_to=130,
            strength=0.75,
        ),
        Relationship(
            id=HUSBAND_REL,
            source_id=HUSBAND,
            target_id=WIFE,
            type=RelationshipType.HUSBAND_OF,
            valid_from=120,
            valid_to=130,
            strength=0.75,
        ),
    ]

    edges = normalize_relationships(relationships)

    assert len(edges) == 1
    edge = edges[0]
    assert edge.id == HUSBAND_REL
    assert edge.relationship_ids == [HUSBAND_REL, WIFE_REL]
    assert edge.source_id == HUSBAND
    assert edge.target_id == WIFE
    assert edge.type == TreeEdgeType.MARRIAGE
    assert set(edge.relationship_types) == {
        RelationshipType.HUSBAND_OF,
        RelationshipType.WIFE_OF,
    }


def test_child_of_is_reoriented_parent_to_child():
    relationship = Relationship(
        id=CHILD_REL,
        source_id=WIFE,
        target_id=HUSBAND,
        type=RelationshipType.CHILD_OF,
        valid_from=120,
        valid_to=130,
        strength=1.0,
    )

    edges = normalize_relationships([relationship])

    assert len(edges) == 1
    assert edges[0].source_id == HUSBAND
    assert edges[0].target_id == WIFE
    assert edges[0].type == TreeEdgeType.PARENT_CHILD
    assert edges[0].relationship_types == [RelationshipType.CHILD_OF]


def test_father_of_and_child_of_for_the_same_pair_become_one_edge():
    relationships = [
        Relationship(
            id=FATHER_REL,
            source_id=PARENT,
            target_id=CHILD,
            type=RelationshipType.FATHER_OF,
            valid_from=7,
            valid_to=37,
            strength=1.0,
        ),
        Relationship(
            id=CHILD_OF_REL,
            source_id=CHILD,
            target_id=PARENT,
            type=RelationshipType.CHILD_OF,
            valid_from=7,
            valid_to=37,
            strength=1.0,
        ),
    ]

    edges = normalize_relationships(relationships)

    assert len(edges) == 1
    assert edges[0].source_id == PARENT
    assert edges[0].target_id == CHILD
    assert edges[0].relationship_ids == [FATHER_REL, CHILD_OF_REL]
    assert set(edges[0].relationship_types) == {
        RelationshipType.FATHER_OF,
        RelationshipType.CHILD_OF,
    }


def test_one_sided_wife_relationship_still_produces_marriage_edge():
    relationship = Relationship(
        id=ONE_SIDED_REL,
        source_id=WIFE,
        target_id=HUSBAND,
        type=RelationshipType.WIFE_OF,
        valid_from=None,
        valid_to=None,
        strength=0.75,
    )

    edges = normalize_relationships([relationship])

    assert len(edges) == 1
    assert edges[0].source_id == HUSBAND
    assert edges[0].target_id == WIFE
    assert edges[0].type == TreeEdgeType.MARRIAGE
    assert edges[0].relationship_ids == [ONE_SIDED_REL]