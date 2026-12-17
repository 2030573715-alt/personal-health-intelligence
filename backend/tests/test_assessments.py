from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from app.analytics.assessment_rules import (
    ASSESSMENT_RULES,
    DIMENSION_BY_METRIC,
    DIMENSION_DEFS,
    TREND_WINDOWS,
)
from app.analytics.assessments import (
    aggregate_labels,
    assess_metric,
    latest_snapshot,
    rebuild_assessments,
    status_code,
)
from app.analytics.metrics import METRICS
from app.models.health_assessment import TREND_LABELS, HealthAssessment
from tests.factories import make_assessment, make_daily_metric

END = date(2026, 12, 31)
HEART_PATTERN = [56, 58, 60, 62, 64] * 8
STEPS_PATTERN = [7000, 7500, 8000, 8500, 9000] * 8
SLEEP_PATTERN = [360, 380, 400, 420, 440] * 8


def add_daily(session, metric: str, day: date, value: float) -> None:
    definition = METRICS[metric]
    if definition.value_field == "value_mean":
        stats = {
            "value_mean": value, "value_median": value,
            "value_min": value, "value_max": value, "value_sum": None,
        }
    else:
        stats = {
            "value_mean": None, "value_median": None,
            "value_min": None, "value_max": None, "value_sum": value,
        }
    session.add(
        make_daily_metric(
            metric=metric, local_date=day, sample_count=1,
            unit=definition.unit, algorithm_version="daily-v1", **stats,
        )
    )


def seed_7day_case(
    session,
    metric: str,
    *,
    baseline_values: list[float],
    reference_values: list[float],
    current_values: list[float],
    end: date = END,
) -> None:
    current_start = end - timedelta(days=6)
    reference_end = current_start - timedelta(days=1)
    reference_start = reference_end - timedelta(days=6)
    baseline_end = reference_start - timedelta(days=1)
    baseline_start = baseline_end - timedelta(days=len(baseline_values) - 1)
    for offset, value in enumerate(baseline_values):
        add_daily(session, metric, baseline_start + timedelta(days=offset), value)
    for offset, value in enumerate(reference_values):
        add_daily(session, metric, reference_start + timedelta(days=offset), value)
    for offset, value in enumerate(current_values):
        add_daily(session, metric, current_start + timedelta(days=offset), value)
    session.flush()


def metric_label(session, metric: str, *, window: str = "7", end: date = END) -> str:
    return assess_metric(session, metric, window, end_date=end).trend_label


def test_direction_rules_and_dimensions_cover_all_metrics() -> None:
    assert set(ASSESSMENT_RULES) == set(METRICS)
    assert set(DIMENSION_BY_METRIC) == set(METRICS)
    assert len(DIMENSION_DEFS) == 5
    assert len(set(DIMENSION_BY_METRIC.values())) == 5
    for key, definition in METRICS.items():
        rule = ASSESSMENT_RULES[key]
        assert rule.direction in {"higher_is_better", "lower_is_better", "toward_target", "context_dependent"}
        if definition.is_core:
            assert rule.direction in {"higher_is_better", "lower_is_better", "toward_target"}
    for key, rule in ASSESSMENT_RULES.items():
        if rule.direction == "toward_target":
            assert rule.target_low is not None and rule.target_high is not None


def test_rising_resting_heart_rate_is_declining_while_rising_steps_improve(session) -> None:
    seed_7day_case(
        session, "resting_heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[65] * 7,
    )
    seed_7day_case(
        session, "steps", baseline_values=STEPS_PATTERN,
        reference_values=[8000] * 7, current_values=[9500] * 7,
    )
    assert metric_label(session, "resting_heart_rate") == "declining"
    assert metric_label(session, "steps") == "improving"


def test_out_of_baseline_overrides_direction_and_hrv_high_is_not_automatically_improving(session) -> None:
    seed_7day_case(
        session, "hrv_sdnn", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[68] * 7,
    )
    row = assess_metric(session, "hrv_sdnn", "7", end_date=END)
    assert row.trend_label == "out_of_baseline"
    assert row.evidence_json["direction"] == "higher_is_better"
    assert row.evidence_json["direction_note"]
    assert row.evidence_json["deviation"]["out_of_baseline"] is True
    assert row.data_sufficiency == "sufficient"


def test_out_of_baseline_threshold_boundary_and_evidence_trace(session) -> None:
    # baseline center=60, IQR=4 -> robust scale 4/1.349 = 2.965 bpm.
    # Current 67 -> |z|=2.36 (below 2.5), current 68 -> |z|=2.70 (above).
    seed_7day_case(
        session, "heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[67] * 7,
    )
    seed_7day_case(
        session, "resting_heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[68] * 7,
    )
    below = assess_metric(session, "heart_rate", "7", end_date=END)
    above = assess_metric(session, "resting_heart_rate", "7", end_date=END)
    assert below.trend_label == "declining"
    assert below.evidence_json["deviation"]["out_of_baseline"] is False
    assert above.trend_label == "out_of_baseline"
    assert above.evidence_json["deviation"]["out_of_baseline"] is True

    evidence = below.evidence_json
    assert evidence["rule_version"] == "trend-v1"
    assert evidence["window"] == "7"
    assert evidence["current"]["valid_days"] == 7
    assert evidence["reference"]["valid_days"] == 7
    assert evidence["baseline"]["sufficient"] is True
    assert evidence["baseline"]["valid_day_count"] >= 30
    assert len(evidence["current"]["values"]) == 7
    assert len(evidence["reference"]["values"]) == 7
    assert evidence["data_sufficiency"]["reasons"] == []
    assert "slope_per_day" in evidence["trend"]
    assert "moving_average_7_current" in evidence["trend"]
    assert "consecutive_days_above_reference" in evidence["trend"]
    assert "moving_average_7_reference" in evidence["trend"]
    assert below.period_start == date(2026, 12, 25)
    assert below.period_end == END


def test_single_day_outlier_does_not_trigger_persistent_out_or_fluctuating(session) -> None:
    seed_7day_case(
        session, "heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[60, 60, 60, 60, 60, 60, 200],
    )
    row = assess_metric(session, "heart_rate", "7", end_date=END)
    assert row.trend_label == "stable"
    assert row.evidence_json["deviation"]["out_of_baseline"] is False
    assert row.evidence_json["trend"]["fluctuation"]["fluctuating"] is False


def test_fluctuating_requires_balanced_both_sides(session) -> None:
    seed_7day_case(
        session, "heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[55, 55, 60, 60, 60, 65, 65],
    )
    row = assess_metric(session, "heart_rate", "7", end_date=END)
    assert row.trend_label == "fluctuating"
    signal = row.evidence_json["trend"]["fluctuation"]
    assert signal["both_sides"] is True
    assert signal["high_day_count"] == 2
    assert signal["low_day_count"] == 2


def test_toward_target_sleep_moves_closer_to_reference_range(session) -> None:
    seed_7day_case(
        session, "sleep_total", baseline_values=SLEEP_PATTERN,
        reference_values=[380] * 7, current_values=[430] * 7,
    )
    row = assess_metric(session, "sleep_total", "7", end_date=END)
    assert row.trend_label == "improving"
    assert row.evidence_json["direction"] == "toward_target"
    assert row.evidence_json["target_low"] == 420
    assert row.evidence_json["target_high"] == 540
    assert row.evidence_json["trend"]["direction_change_z"] > 0.5


def test_insufficient_data_is_explicit_for_missing_current_or_baseline(session) -> None:
    # heart_rate has baseline history only
    current_start = END - timedelta(days=6)
    baseline_end = current_start - timedelta(days=8)
    for offset, value in enumerate(HEART_PATTERN):
        add_daily(session, "heart_rate", baseline_end - timedelta(days=39 - offset), value)
    session.flush()
    missing_current = assess_metric(session, "heart_rate", "7", end_date=END)
    assert missing_current.trend_label == "insufficient_data"
    assert missing_current.data_sufficiency == "insufficient"
    reasons = missing_current.evidence_json["data_sufficiency"]["reasons"]
    assert any("current_valid_days" in reason for reason in reasons)
    assert any("reference_valid_days" in reason for reason in reasons)

    # resting_heart_rate has reference/current but only 7 days of baseline history
    seed_7day_case(
        session, "resting_heart_rate", baseline_values=[],
        reference_values=[60] * 7, current_values=[60] * 7,
    )
    missing_baseline = assess_metric(session, "resting_heart_rate", "7", end_date=END)
    assert missing_baseline.trend_label == "insufficient_data"
    assert any("baseline_valid_days" in reason for reason in missing_baseline.evidence_json["data_sufficiency"]["reasons"])


def test_aggregate_labels_does_not_hide_abnormal_or_missing() -> None:
    assert aggregate_labels(["stable", "out_of_baseline"]) == "out_of_baseline"
    assert aggregate_labels(["stable", "declining"]) == "declining"
    assert aggregate_labels(["stable", "fluctuating"]) == "fluctuating"
    assert aggregate_labels(["stable", "insufficient_data"]) == "insufficient_data"
    assert aggregate_labels(["stable", "improving"]) == "improving"
    assert aggregate_labels(["stable", "stable"]) == "stable"
    assert status_code("out_of_baseline") == "attention"
    assert status_code("declining") == "attention"
    assert status_code("insufficient_data") == "insufficient_data"
    assert status_code("stable") == "stable"
    assert status_code("improving") == "stable"


def test_rebuild_assessments_is_deterministic_and_preserves_other_versions(session) -> None:
    start = END - timedelta(days=59)
    for offset in range(60):
        add_daily(session, "heart_rate", start + timedelta(days=offset), 60.0)
    session.flush()
    session.add(
        make_assessment(
            rule_version="legacy-v0", dimension="heart", metric="heart_rate",
            period_start=date(2026, 1, 1), period_end=date(2026, 1, 7),
        )
    )
    session.flush()
    first = rebuild_assessments(session, end_date=END)
    assert first.total_rows == 120
    assert first.metric_rows == 96
    assert first.dimension_rows == 20
    assert first.overall_rows == 4
    assert session.query(HealthAssessment).filter(HealthAssessment.rule_version == "trend-v1").count() == 120
    assert session.query(HealthAssessment).filter(HealthAssessment.rule_version == "legacy-v0").count() == 1

    overall, dimensions, metrics = latest_snapshot(session, "30")
    assert overall is not None
    assert len(dimensions) == 5
    assert len(metrics) == 24
    assert overall.trend_label in TREND_LABELS
    assert all(row.trend_label in TREND_LABELS for row in dimensions + metrics)
    assert len(overall.evidence_json["top_changes"]) <= 3
    first_evidence = next(row for row in metrics if row.metric == "heart_rate").evidence_json

    second = rebuild_assessments(session, end_date=END)
    assert second.total_rows == 120
    assert session.query(HealthAssessment).filter(HealthAssessment.rule_version == "legacy-v0").count() == 1
    _, _, metrics_again = latest_snapshot(session, "30")
    second_evidence = next(row for row in metrics_again if row.metric == "heart_rate").evidence_json
    assert json.dumps(first_evidence, sort_keys=True) == json.dumps(second_evidence, sort_keys=True)


def test_generated_summary_avoids_diagnostic_phrases(session) -> None:
    start = END - timedelta(days=59)
    for offset in range(60):
        add_daily(session, "heart_rate", start + timedelta(days=offset), 60.0)
    session.flush()
    rebuild_assessments(session, end_date=END)
    banned = ("确诊", "诊断为", "患有", "疾病", "病因", "治疗", "治愈", "处方", "用药")
    rows = session.query(HealthAssessment).all()
    for row in rows:
        text = json.dumps(row.evidence_json, ensure_ascii=False)
        for token in banned:
            assert token not in text, (row.id, token)


def test_direction_change_threshold_boundary(session) -> None:
    # scale = 4/1.349 = 2.965; change 1.4 -> 0.472 (stable), 1.5 -> 0.506 (declining).
    seed_7day_case(
        session, "heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[61.4] * 7,
    )
    seed_7day_case(
        session, "resting_heart_rate", baseline_values=HEART_PATTERN,
        reference_values=[60] * 7, current_values=[61.5] * 7,
    )
    just_inside = assess_metric(session, "heart_rate", "7", end_date=END)
    just_outside = assess_metric(session, "resting_heart_rate", "7", end_date=END)
    assert just_inside.trend_label == "stable"
    assert just_inside.evidence_json["trend"]["direction_change_z"] > -0.5
    assert just_outside.trend_label == "declining"
    assert just_outside.evidence_json["trend"]["direction_change_z"] < -0.5


def test_attention_summary_names_the_attention_state() -> None:
    from app.analytics.assessments import _summary_for_labels

    for label in ("out_of_baseline", "declining", "fluctuating"):
        summary = _summary_for_labels(
            window="30", members=[object()], label=label,
            attention_names=["sleep_total"], missing_names=[],
        )
        assert "值得关注" in summary
        assert "sleep_total" in summary
        assert "处于个人基线相关范围或改善方向" not in summary
