from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.analytics.scoring.config import load_rules, rating_for
from app.analytics.scoring.engine import (
    _build_dimension,
    _overall_from_dimensions,
    _personal_anchor_score,
    rebuild_scoring,
)
from app.models.daily_metric import DailyMetric
from app.models.v3_assessment import AssessmentRun, FactorAssessment, ScoringRuleVersion


def test_five_grade_boundaries_are_continuous_and_unrounded():
    assert rating_for(0) == "明显异常"
    assert rating_for(2.999) == "明显异常"
    assert rating_for(3) == "不太理想"
    assert rating_for(4.999) == "不太理想"
    assert rating_for(5) == "一般"
    assert rating_for(6.999) == "一般"
    assert rating_for(7) == "比较健康"
    assert rating_for(8.999) == "比较健康"
    assert rating_for(9) == "状态很好"
    assert rating_for(10) == "状态很好"
    assert rating_for(None) is None


def test_personal_anchors_clip_and_directions():
    higher = {"direction": "higher_is_better", "anchors": {"full_z": 1.0, "zero_z": -1.5}}
    assert _personal_anchor_score(higher, 54, {"center": 50, "scale": 4})[0] == 10.0
    assert _personal_anchor_score(higher, 44, {"center": 50, "scale": 4})[0] == 0.0
    assert _personal_anchor_score(higher, 50, {"center": 50, "scale": 4})[0] == 6.0
    lower = {"direction": "lower_is_better", "anchors": {"full_z": 1.0, "zero_z": 1.5}}
    assert _personal_anchor_score(lower, 58, {"center": 60, "scale": 2})[0] == 10.0
    assert _personal_anchor_score(lower, 63, {"center": 60, "scale": 2})[0] == 0.0
    two = {"direction": "two_sided", "anchors": {"full_band_z": 0.5, "zero_band_z": 2.0}}
    assert _personal_anchor_score(two, 15, {"center": 15, "scale": 1})[0] == 10.0
    assert _personal_anchor_score(two, 16, {"center": 15, "scale": 1})[0] == 6.67
    assert _personal_anchor_score(two, 17, {"center": 15, "scale": 1})[0] == 0.0


def _add_daily(session, metric: str, field: str, day: date, value: float) -> None:
    session.add(DailyMetric(
        local_date=day, metric=metric, value_mean=value if field == "value_mean" else None,
        value_sum=value if field == "value_sum" else None, sample_count=1, unit="ms",
        algorithm_version="daily-v1", computed_at=datetime.now(timezone.utc),
    ))


def test_rebuild_scoring_is_deterministic_missing_not_zero_and_versioned(session) -> None:
    # Only HRV has data: current 30d = 52, baseline 90d = 50 with min scale 1.0
    # => z=+2 => factor score 10/10; recovery is the only valid dimension.
    end = date(2026, 12, 16)
    for offset in range(90, 0, -1):
        _add_daily(session, "hrv_sdnn", "value_mean", end - timedelta(days=29 + offset), 50.0)
    for offset in range(29, -1, -1):
        _add_daily(session, "hrv_sdnn", "value_mean", end - timedelta(days=offset), 52.0)
    session.commit()

    first = rebuild_scoring(session)
    session.commit()
    assert first is not None
    assert first["overall_score"] is None  # only 1 of 4 dimensions valid (weight 0.4)
    assert first["status"] == "insufficient_data"
    assert first["valid_dimension_count"] == 1
    assert first["dimension_scores"]["recovery"] == 100.0
    assert first["dimension_scores"]["exercise"] is None

    run = session.scalars(select(AssessmentRun).order_by(AssessmentRun.id)).one()
    assert run.status == "insufficient_data" and run.valid_dimension_count == 1
    factors = {f.factor_key: f for f in session.scalars(select(FactorAssessment)).all()}
    assert factors["hrv_sdnn"].score == 10.0
    assert factors["hrv_sdnn"].rating == "状态很好"
    assert factors["hrv_sdnn"].included_in_dimension is True
    assert factors["hrv_sdnn"].baseline_json["center"] == 50.0
    assert factors["hrv_sdnn"].baseline_json["scale"] == 1.0
    assert factors["hrv_sdnn"].explanation_json["comparison"]["direction"] == "above_baseline"
    # display-only / missing factors are never 0-point averages
    assert factors["oxygen_saturation"].score is None
    assert factors["oxygen_saturation"].included_in_dimension is False
    assert factors["workout_count"].score is None
    assert factors["steps"].score is None  # no data at all
    # one rule version record and rewrite does not duplicate the snapshot
    assert session.query(ScoringRuleVersion).count() == 1
    second = rebuild_scoring(session)
    session.commit()
    assert second is not None
    assert session.query(AssessmentRun).count() == 1
    factors2 = {f.factor_key: f for f in session.scalars(select(FactorAssessment)).all()}
    assert factors2["hrv_sdnn"].score == 10.0


def test_dimension_weights_renormalize_valid_only_and_stress_needs_two_signals():
    rules = load_rules()
    recovery = next(d for d in rules["dimensions"] if d["key"] == "recovery")
    records = [
        {"dimension_key": "recovery", "factor_key": "sleep_total", "score": 8.0, "included_in_dimension": True,
         "coverage_json": {"ratio": 1.0}, "explanation_code": "clinical_anchor_linear", "exclusion_reason": None},
        {"dimension_key": "recovery", "factor_key": "hrv_sdnn", "score": 4.0, "included_in_dimension": True,
         "coverage_json": {"ratio": 1.0}, "explanation_code": "personal_baseline_anchor", "exclusion_reason": None},
        {"dimension_key": "recovery", "factor_key": "resting_heart_rate", "score": None, "included_in_dimension": False,
         "coverage_json": {"ratio": 0.0}, "explanation_code": "insufficient_current_data", "exclusion_reason": "insufficient_current_data"},
    ]
    result = _build_dimension(recovery, records, {}, "factor-rules-3.0.0")
    # weights 3 and 3 -> (8*3 + 4*3)/6 *10 = 60; missing factors do NOT enter as zero
    assert result["score"] == 60.0
    assert result["valid_factor_count"] == 2
    assert result["missing_factor_count"] == 3
    assert result["status"] == "partial"
    assert result["explanation_json"]["valid_weight"] == 6.0
    assert result["explanation_json"]["planned_weight"] == 16.0

    stress = next(d for d in rules["dimensions"] if d["key"] == "stress")
    one_signal = [{"dimension_key": "stress", "factor_key": "stress_autonomic", "score": 8.0,
                   "included_in_dimension": True, "coverage_json": {"ratio": 1.0},
                   "explanation_code": "inferred_composite_mean", "exclusion_reason": None}]
    assert _build_dimension(stress, one_signal, {}, "factor-rules-3.0.0")["score"] is None


def test_overall_needs_two_dimensions_and_60_percent_valid_weight():
    def dim(key, weight, score):
        return {"dimension_key": key, "dimension_weight": weight, "score": score, "data_coverage": 0.9}

    all_four = _overall_from_dimensions([dim("recovery", .4, 60), dim("exercise", .3, 80), dim("behavior", .2, 70), dim("stress", .1, 40)])
    assert all_four["overall_score"] == 66.0
    assert all_four["overall_status"] == "sufficient"
    partial = _overall_from_dimensions([dim("recovery", .4, 60), dim("exercise", .3, 80), dim("behavior", .2, 70), dim("stress", .1, None)])
    assert partial["overall_score"] == round((60 * .4 + 80 * .3 + 70 * .2) / .9, 2)
    assert partial["overall_status"] == "partial"
    assert _overall_from_dimensions([dim("recovery", .4, 60)])["overall_score"] is None
    assert _overall_from_dimensions([dim("recovery", .4, 60), dim("stress", .1, 70)])["overall_score"] is None
    assert _overall_from_dimensions([dim("recovery", .4, 60), dim("behavior", .2, 70)])["overall_score"] is not None
