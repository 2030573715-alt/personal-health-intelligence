from __future__ import annotations

from datetime import date, timedelta

from app.analytics.baselines import (
    baseline_window_label,
    compute_baseline,
    list_baselines,
    rebuild_baselines,
)
from tests.factories import make_daily_metric


def _add_days(session, *, metric, dates, values, sample_counts=None, unit="count/min"):
    for index, (local_date, value) in enumerate(zip(dates, values, strict=True)):
        session.add(
            make_daily_metric(
                metric=metric,
                local_date=local_date,
                value_mean=value,
                value_median=value,
                value_min=value,
                value_max=value,
                unit=unit,
                sample_count=(sample_counts or [1] * len(values))[index],
            )
        )
    session.flush()


def test_baseline_median_iqr_valid_days_and_sample_count(session) -> None:
    # 15 valid days spread over a 30-day window: 15 missing calendar days must
    # reduce coverage, not become zero-valued days.
    dates = [date(2026, 11, 1) + timedelta(days=2 * i) for i in range(15)]
    values = [60 + i for i in range(15)]
    _add_days(session, metric="heart_rate", dates=dates, values=values, sample_counts=[2] * 15)
    result = compute_baseline(session, "heart_rate", "30")
    assert result is not None
    assert result.window_start == date(2026, 10, 31)
    assert result.window_end == date(2026, 11, 29)
    assert result.window_days == 30
    assert result.valid_day_count == 15
    assert result.sample_count == 30
    assert result.sufficient is True
    assert result.center_value == 67.0
    assert result.dispersion_low == 63.5
    assert result.dispersion_high == 70.5
    assert result.algorithm_version == "baseline-median-iqr-v1"


def test_baseline_excludes_implausible_values(session) -> None:
    dates = [date(2026, 12, 1) + timedelta(days=i) for i in range(16)]
    values = [60.0] * 15 + [500.0]  # 500 bpm is outside the 20-250 guard
    _add_days(session, metric="heart_rate", dates=dates, values=values)
    result = compute_baseline(session, "heart_rate", "30")
    assert result is not None
    assert result.excluded_day_count == 1
    assert result.valid_day_count == 15
    assert result.sufficient is True
    assert result.center_value == 60.0
    assert result.dispersion_low == 60.0
    assert result.dispersion_high == 60.0
    assert result.sample_count == 15


def test_baseline_requires_enough_days_for_sparse_vo2max(session) -> None:
    dates = [date(2026, 12, 1) + timedelta(days=i) for i in range(19)]
    _add_days(session, metric="vo2max", dates=dates, values=[40.0] * 19, unit="mL/min·kg")
    result = compute_baseline(session, "vo2max", "30")
    assert result is not None
    assert result.minimum_valid_days == 20
    assert result.valid_day_count == 19
    assert result.sufficient is False
    assert result.center_value is None
    assert result.dispersion_low is None
    assert result.dispersion_high is None
    assert result.sample_count == 19

    session.add(
        make_daily_metric(
            metric="vo2max", local_date=date(2026, 12, 20),
            value_mean=40.0, unit="mL/min·kg", sample_count=1,
        )
    )
    session.flush()
    second = compute_baseline(session, "vo2max", "30")
    assert second is not None
    assert second.valid_day_count == 20
    assert second.sufficient is True
    assert second.center_value == 40.0


def test_baseline_uses_daily_values_equally_not_sample_weight(session) -> None:
    dates = [date(2026, 12, 1) + timedelta(days=i) for i in range(15)]
    values = [60.0] * 8 + [100.0] * 7
    # High-value days have 1000 samples each; if sample counts were weights the
    # centre would be dominated by 100.  The daily-value median is 60.
    sample_counts = [1] * 8 + [1000] * 7
    _add_days(session, metric="heart_rate", dates=dates, values=values, sample_counts=sample_counts)
    result = compute_baseline(session, "heart_rate", "30")
    assert result is not None
    assert result.center_value == 60.0
    assert result.sample_count == 7008
    assert result.valid_day_count == 15


def test_rebuild_baselines_windows_and_insufficient_365(session) -> None:
    dates = [date(2026, 9, 1) + timedelta(days=i) for i in range(100)]
    _add_days(session, metric="heart_rate", dates=dates, values=[70.0] * 100)
    result = rebuild_baselines(session)
    assert result.total_rows == 4
    assert result.sufficient_rows == 3
    assert result.insufficient_rows == 1
    rows = list_baselines(session, "heart_rate")
    assert [row.window_days for row in rows] == [30, 90, 100, 365]
    assert baseline_window_label(100) == "all"
    assert [row.center_value for row in rows] == [70.0, 70.0, 70.0, None]
    assert all(row.algorithm_version == "baseline-median-iqr-v1" for row in rows)


def test_baseline_missing_metric_returns_none(session) -> None:
    assert compute_baseline(session, "heart_rate", "30") is None
    assert rebuild_baselines(session).total_rows == 0


def test_rebuild_baselines_keeps_other_algorithm_versions(session) -> None:
    from tests.factories import make_baseline

    legacy = make_baseline(
        metric="heart_rate",
        algorithm_version="legacy-v0",
        window_start=date(2026, 1, 1),
        window_end=date(2026, 1, 30),
        window_days=30,
        valid_day_count=10,
        center_value=60.0,
    )
    session.add(legacy)
    session.flush()
    result = rebuild_baselines(session)
    assert result.total_rows == 0
    rows = list_baselines(session, "heart_rate")
    assert [(row.algorithm_version, row.window_start) for row in rows] == [
        ("legacy-v0", date(2026, 1, 1))
    ]
