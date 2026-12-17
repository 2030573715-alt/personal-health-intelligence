from __future__ import annotations

from contextlib import contextmanager

from app.analytics import cli
from tests.analytics_fixtures import add_sample, local_utc, make_analytics_batch
from app.analytics.daily_metrics import rebuild_daily_metrics
from app.models.health_assessment import HealthAssessment
from app.models.health_sample import HealthSample


def test_cli_rebuild_uses_session_and_prints_summary(session_factory, monkeypatch, capsys) -> None:
    with session_factory() as session:
        batch_id = make_analytics_batch(session)
        add_sample(
            session, batch_id, "cli-hr",
            "HKQuantityTypeIdentifierHeartRate",
            start_utc=local_utc(2026, 12, 1, 9),
            end_utc=local_utc(2026, 12, 1, 9, 1),
            value_numeric=60,
            unit="count/min",
        )
        session.commit()

    @contextmanager
    def fake_scope():
        session = session_factory()
        try:
            yield session
            session.commit()
        finally:
            session.close()

    monkeypatch.setattr(cli, "session_scope", fake_scope)
    exit_code = cli.main(["rebuild"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"status": "completed"' in captured.out
    assert '"daily_total_rows": 1' in captured.out
    assert '"baseline_total_rows": 4' in captured.out
    assert '"assessment_total_rows": 120' in captured.out

    with session_factory() as session:
        assert session.query(HealthSample).count() == 1
        assert session.query(HealthAssessment).count() == 120

    exit_code = cli.main(["assess"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"status": "completed"' in captured.out
    assert '"assessment_total_rows": 120' in captured.out
