from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.health_sample import HealthSample
from app.repositories import HealthSampleRepository
from tests.factories import make_batch, make_sample, sample_fields
from tests.helpers import hash_for


def test_bulk_insert_ignores_duplicate_source_hash(session) -> None:
    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    rows = [sample_fields(batch_id, label="dup-1"), sample_fields(batch_id, label="dup-2")]
    assert repo.bulk_insert_ignore_conflicts(rows) == 2
    assert repo.bulk_insert_ignore_conflicts(rows) == 0
    assert repo.count_for_batch(batch_id) == 2
    assert repo.get_by_source_hash(hash_for("dup-1")) is not None


def test_orm_unique_source_hash_constraint(session) -> None:
    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    repo.add(make_sample(batch_id, label="unique-1"))
    session.commit()

    duplicate = make_sample(batch_id, label="unique-1")
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    assert repo.count() == 1
