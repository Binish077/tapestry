import json

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Entity, Relationship, Resource
from app.seed import SEED_FILE, entity_id_for_seed_key, load_seed_data


def test_seed_is_repeatable():
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        first_counts = load_seed_data(session, data)
        session.commit()
        second_counts = load_seed_data(session, data)
        session.commit()

        assert first_counts["entities_added"] == len(data["entities"])
        assert first_counts["relationships_added"] == len(data["relationships"])
        assert first_counts["resources_added"] == len(data["resources"])
        assert second_counts["entities_added"] == 0
        assert second_counts["relationships_added"] == 0
        assert second_counts["resources_added"] == 0
        assert session.scalar(select(func.count()).select_from(Entity)) == len(data["entities"])
        assert session.scalar(select(func.count()).select_from(Relationship)) == len(
            data["relationships"]
        )
        assert session.scalar(select(func.count()).select_from(Resource)) == len(
            data["resources"]
        )
        rhaenys_years = sorted(
            (person.active_from, person.active_to)
            for person in session.scalars(select(Entity).where(Entity.name == "Rhaenys Targaryen"))
        )
        assert rhaenys_years == [(-26, 10), (74, 129)]


def test_undated_person_keeps_identity_when_years_are_added():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    person = {
        "key": "corlys",
        "type": "person",
        "name": "Corlys Velaryon",
        "active_from": None,
        "active_to": None,
    }
    dated = {**person, "active_from": 53, "active_to": 132}

    with Session(engine) as session:
        load_seed_data(session, {"entities": [person], "relationships": [], "resources": []})
        session.commit()
        counts = load_seed_data(
            session, {"entities": [dated], "relationships": [], "resources": []}
        )
        session.commit()

        stored = session.scalars(select(Entity).where(Entity.name == "Corlys Velaryon")).all()
        assert counts["entities_added"] == 0
        assert len(stored) == 1
        assert stored[0].id == entity_id_for_seed_key("corlys")
        assert (stored[0].active_from, stored[0].active_to) == (53, 132)