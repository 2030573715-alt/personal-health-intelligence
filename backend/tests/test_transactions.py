from __future__ import annotations

import pytest

from app.repositories import HealthSampleRepository, ImportBatchRepository
from app.db.session import session_scope
from tests.factories import make_batch, make_sample


def test_session_scope_rolls_back_on_exception(session_factory) -> None:
    with pytest.raises(RuntimeError):
        with session_scope(session_factory) as session:
            batch_id = make_batch(session)
            HealthSampleRepository(session).add(make_sample(batch_id, label="rolled-back"))
            raise RuntimeError("force rollback")

    with session_scope(session_factory) as session:
        assert ImportBatchRepository(session).count() == 0
        assert HealthSampleRepository(session).count() == 0


def test_session_scope_commits_on_success(session_factory) -> None:
    with session_scope(session_factory) as session:
        batch_id = make_batch(session)
        HealthSampleRepository(session).add(make_sample(batch_id, label="committed"))

    with session_scope(session_factory) as session:
        assert ImportBatchRepository(session).count() == 1
        assert HealthSampleRepository(session).count() == 1
