from app.scraper.validate import validate_claims

VISERYS = ["Viserys I Targaryen", 77]
RHAENYRA = ["Rhaenyra Targaryen", 97]
RHAENYS_CONQUEST = ["Rhaenys Targaryen", -26]
RHAENYS_QUEEN = ["Rhaenys Targaryen", 74]


def _person(name, birth_year, **extra):
    return {"type": "person", "name": name, "active_from": birth_year, **extra}


def _relationship(source_key, target_key, **extra):
    return {
        "source_key": source_key,
        "target_key": target_key,
        "type": "father_of",
        "strength": 95,
        **extra,
    }


def _review(result):
    return [(item.kind, item.reasons, item.record) for item in result.review]


def test_accepts_a_father_relationship_when_both_people_are_known():
    result = validate_claims(
        [
            _person("Viserys I Targaryen", 77, active_to=129),
            _person("Rhaenyra Targaryen", 97),
        ],
        [_relationship(VISERYS, RHAENYRA)],
        [],
        [],
    )

    assert [claim.key for claim in result.accepted.entities] == [
        ("Rhaenyra Targaryen", 97),
        ("Viserys I Targaryen", 77),
    ]
    assert len(result.accepted.relationships) == 1
    assert result.accepted.relationships[0].strength == 95
    assert result.review == []


def test_same_name_and_different_birth_years_stay_distinct():
    result = validate_claims(
        [
            _person("Rhaenys Targaryen", -26, active_to=10),
            _person("Rhaenys Targaryen", 74, active_to=129),
        ],
        [_relationship(RHAENYS_CONQUEST, RHAENYS_QUEEN, type="sibling_of", strength=40)],
        [],
        [],
    )

    assert [claim.key for claim in result.accepted.entities] == [
        ("Rhaenys Targaryen", -26),
        ("Rhaenys Targaryen", 74),
    ]
    assert result.accepted.relationships[0].source_key == ("Rhaenys Targaryen", -26)
    assert result.accepted.relationships[0].target_key == ("Rhaenys Targaryen", 74)
    assert result.review == []


def test_unknown_birth_year_sorts_after_a_known_birth_year():
    result = validate_claims(
        [
            _person("Alys Rivers", None),
            _person("Alys Rivers", 80),
        ],
        [],
        [],
        [],
    )

    assert [claim.key for claim in result.accepted.entities] == [
        ("Alys Rivers", 80),
        ("Alys Rivers", None),
    ]


def test_routes_a_missing_strength_to_review():
    result = validate_claims(
        [_person("Viserys I Targaryen", 77), _person("Rhaenyra Targaryen", 97)],
        [_relationship(VISERYS, RHAENYRA, strength=None)],
        [],
        [],
    )

    assert result.accepted.relationships == []
    assert _review(result) == [
        (
            "relationship",
            ["strength_missing"],
            {
                "source_key": ("Viserys I Targaryen", 77),
                "target_key": ("Rhaenyra Targaryen", 97),
                "type": "father_of",
                "strength": None,
                "valid_from": None,
                "valid_to": None,
            },
        )
    ]


def test_routes_an_unknown_entity_to_review():
    result = validate_claims(
        [_person("Viserys I Targaryen", 77)],
        [_relationship(VISERYS, RHAENYRA)],
        [],
        [],
    )

    assert result.accepted.relationships == []
    assert result.review[0].kind == "relationship"
    assert result.review[0].reasons == ["unknown_entity"]


def test_a_conflicting_duplicate_entity_is_excluded_from_accepted_keys():
    result = validate_claims(
        [
            _person("Rhaenyra Targaryen", 97, house=None),
            _person("Rhaenyra Targaryen", 97, house="Targaryen"),
        ],
        [_relationship(VISERYS, RHAENYRA)],
        [],
        [],
    )

    assert result.accepted.entities == []
    assert [item.reasons for item in result.review if item.kind == "entity"] == [
        ["duplicate_key"],
        ["duplicate_key"],
    ]
    assert result.review[-1].kind == "relationship"
    assert result.review[-1].reasons == ["unknown_entity"]


def test_identical_duplicates_collapse_to_one_record():
    person = _person("Rhaenyra Targaryen", 97)
    relationship = _relationship(VISERYS, RHAENYRA)

    result = validate_claims(
        [_person("Viserys I Targaryen", 77), person, person],
        [relationship, relationship],
        [],
        [],
    )

    assert [claim.key for claim in result.accepted.entities] == [
        ("Rhaenyra Targaryen", 97),
        ("Viserys I Targaryen", 77),
    ]
    assert len(result.accepted.relationships) == 1
    assert result.review == []


def test_routes_a_self_reference_to_review():
    result = validate_claims(
        [_person("Rhaenyra Targaryen", 97)],
        [_relationship(RHAENYRA, RHAENYRA)],
        [],
        [],
    )

    assert result.accepted.relationships == []
    assert result.review[0].reasons == ["self_reference"]


def test_accepts_a_battle_whose_victor_is_on_a_side():
    result = validate_claims(
        [_person("Rhaenyra Targaryen", 97), _person("Viserys I Targaryen", 77)],
        [],
        [
            {
                "key": "rooks-rest",
                "name": "Rook's Rest",
                "valid_from": 129,
                "valid_to": 129,
                "victor_key": RHAENYRA,
                "side_1_keys": [RHAENYRA],
                "side_2_keys": [VISERYS],
            }
        ],
        [],
    )

    assert len(result.accepted.battles) == 1
    assert result.accepted.battles[0].victor_key == ("Rhaenyra Targaryen", 97)
    assert result.review == []


def test_routes_a_victor_who_is_on_neither_side_to_review():
    result = validate_claims(
        [
            _person("Rhaenyra Targaryen", 97),
            _person("Viserys I Targaryen", 77),
            _person("Rhaenys Targaryen", 74),
        ],
        [],
        [
            {
                "key": "rooks-rest",
                "name": "Rook's Rest",
                "victor_key": RHAENYS_QUEEN,
                "side_1_keys": [RHAENYRA],
                "side_2_keys": [VISERYS],
            }
        ],
        [],
    )

    assert result.accepted.battles == []
    assert result.review[0].kind == "battle"
    assert result.review[0].reasons == ["victor_not_on_side"]


def test_routes_an_empty_battle_side_to_review():
    result = validate_claims(
        [_person("Rhaenyra Targaryen", 97)],
        [],
        [
            {
                "key": "rooks-rest",
                "name": "Rook's Rest",
                "side_1_keys": [],
                "side_2_keys": [RHAENYRA],
            }
        ],
        [],
    )

    assert result.accepted.battles == []
    assert result.review[0].reasons == ["empty_side"]


def test_routes_an_incomplete_resource_to_review():
    result = validate_claims(
        [_person("Rhaenyra Targaryen", 97)],
        [],
        [],
        [
            {
                "key": "syrax",
                "owner_key": RHAENYRA,
                "name": "Syrax",
                "type": "dragon",
                "value": "",
                "strength": None,
            },
            {
                "key": "gold",
                "owner_key": VISERYS,
                "name": "Treasury",
                "type": "gold",
                "value": "vast",
                "strength": 70,
            },
        ],
    )

    assert result.accepted.resources == []
    assert [(item.reasons, item.record["key"]) for item in result.review] == [
        (["unknown_entity"], "gold"),
        (["strength_missing", "value_missing"], "syrax"),
    ]


def test_routes_invalid_rows_to_review_without_dropping_the_rest():
    result = validate_claims(
        [
            "not-a-record",
            {"type": "person", "name": "Viserys I Targaryen", "active_from": 130, "active_to": 129},
            _person("Rhaenyra Targaryen", 97),
        ],
        [{"source_key": "rhaenys-conquest", "target_key": RHAENYRA, "type": "father_of"}],
        [],
        [],
    )

    assert [claim.key for claim in result.accepted.entities] == [("Rhaenyra Targaryen", 97)]
    assert [item.reasons for item in result.review] == [["invalid"], ["invalid"], ["invalid"]]
    assert result.review[0].record == {"value": "not-a-record"}


def test_repeated_validation_returns_the_same_document():
    entities = [
        _person("Alys Rivers", None),
        _person("Rhaenyra Targaryen", 97),
        _person("Viserys I Targaryen", 77),
    ]
    relationships = [
        _relationship(VISERYS, RHAENYRA),
        _relationship(RHAENYRA, RHAENYRA, strength=None),
    ]
    battles = [
        {
            "key": "gullet",
            "name": "Battle of the Gullet",
            "side_1_keys": [RHAENYRA],
            "side_2_keys": [VISERYS],
        }
    ]
    resources = [
        {
            "key": "syrax",
            "owner_key": RHAENYRA,
            "name": "Syrax",
            "type": "dragon",
            "value": "one dragon",
            "strength": 90,
        }
    ]

    first = validate_claims(entities, relationships, battles, resources)
    second = validate_claims(entities, relationships, battles, resources)

    assert first.model_dump() == second.model_dump()
    assert [item.kind for item in first.review] == ["relationship"]
    assert first.review[0].reasons == ["strength_missing", "self_reference"]
