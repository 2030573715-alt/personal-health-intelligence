from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.health_assessment import HealthAssessment
from app.models.import_batch import ImportBatch
from app.repositories import HealthSampleRepository
from tests.factories import make_assessment, make_batch, make_sample


def test_import_batch_status_check(session) -> None:
    batch = ImportBatch(started_at=datetime.now(timezone.utc), status="bogus")
    session.add(batch)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_health_sample_requires_a_value(session) -> None:
    batch_id = make_batch(session)
    invalid = make_sample(batch_id, label="no-value", value_numeric=None, value_text=None)
    session.add(invalid)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_health_assessment_trend_label_check(session) -> None:
    invalid = make_assessment(trend_label="not_a_trend")
    session.add(invalid)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
