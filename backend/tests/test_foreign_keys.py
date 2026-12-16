from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.import_batch import ImportBatch
from app.repositories import HealthSampleRepository
from app.repositories import ImportBatchRepository
from tests.factories import make_batch, make_sample, sample_fields


def test_invalid_import_batch_id_is_rejected(session) -> None:
    invalid = make_sample(999999, label="invalid-fk")
    session.add(invalid)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_deleting_batch_with_samples_is_restricted(session) -> None:
    batch_id = make_batch(session)
    batch = session.get(ImportBatch, batch_id)
    HealthSampleRepository(session).add(make_sample(batch_id, label="fk-restrict"))
    session.commit()
    with pytest.raises(IntegrityError):
        ImportBatchRepository(session).delete(batch)
        session.commit()
    session.rollback()
    assert HealthSampleRepository(session).count_for_batch(batch_id) == 1
