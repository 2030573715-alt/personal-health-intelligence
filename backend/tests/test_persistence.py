from __future__ import annotations

from sqlalchemy import func, select

from app.db.session import build_engine, build_session_factory
from app.models.health_sample import HealthSample
from app.repositories import HealthSampleRepository, ImportBatchRepository
from tests.factories import make_batch, make_sample
from tests.helpers import hash_for


def test_data_survives_engine_restart(database_url: str) -> None:
    engine = build_engine(database_url)
    factory = build_session_factory(engine)
    with factory() as session:
        batch_id = make_batch(session)
        HealthSampleRepository(session).add(make_sample(batch_id, label="persisted"))
        session.commit()
    engine.dispose()

    new_engine = build_engine(database_url)
    new_factory = build_session_factory(new_engine)
    with new_factory() as session:
        assert HealthSampleRepository(session).get_by_source_hash(hash_for("persisted")) is not None
        assert session.scalar(select(func.count()).select_from(HealthSample)) == 1
        assert ImportBatchRepository(session).count() == 1
    new_engine.dispose()
