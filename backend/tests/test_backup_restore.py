from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select

from app.db.backup import backup_database, restore_database
from app.db.session import build_engine, build_session_factory
from app.models.health_sample import HealthSample
from app.repositories import HealthSampleRepository
from tests.factories import make_batch, make_sample
from tests.helpers import hash_for


def test_backup_and_restore_round_trip(database_url: str, tmp_path: Path) -> None:
    engine = build_engine(database_url)
    factory = build_session_factory(engine)
    with factory() as session:
        batch_id = make_batch(session)
        HealthSampleRepository(session).add(make_sample(batch_id, label="backup-roundtrip"))
        session.commit()
    engine.dispose()

    backup_path = tmp_path / "phi_backup.db"
    assert backup_database(database_url, backup_path) == backup_path
    assert backup_path.exists()

    engine = build_engine(database_url)
    factory = build_session_factory(engine)
    with factory() as session:
        sample = HealthSampleRepository(session).get_by_source_hash(hash_for("backup-roundtrip"))
        HealthSampleRepository(session).delete(sample)
        session.commit()
        assert session.scalar(select(func.count()).select_from(HealthSample)) == 0
    engine.dispose()

    assert restore_database(backup_path, database_url) == Path(database_url.removeprefix("sqlite:///"))
    engine = build_engine(database_url)
    factory = build_session_factory(engine)
    with factory() as session:
        assert HealthSampleRepository(session).get_by_source_hash(hash_for("backup-roundtrip")) is not None
        assert session.scalar(select(func.count()).select_from(HealthSample)) == 1
    engine.dispose()
