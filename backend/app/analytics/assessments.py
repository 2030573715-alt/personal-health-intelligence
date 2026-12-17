"""Phase 5 trend assessment and health summary engine (rule version trend-v1).

The engine is deterministic and explainable.  It never produces a 0-100 health
score, a diagnosis, or a causal claim.  Metric-level results carry the current
window, preceding reference window, personal baseline window, valid-day counts,
all thresholds used, and daily values needed to reproduce the label.
"""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analytics.assessment_rules import (
    ASSESSMENT_RULES,
    ATTENTION_LABELS,
    DIMENSION_BY_CODE,
    DIMENSION_BY_METRIC,
    DIMENSION_DEFS,
    DIMENSION_LABEL_PRIORITY,
    DIRECTION_CHANGE_Z,
    FLUCTUATION_BALANCE_RATIO,
    FLUCTUATION_HIGH_Z,
    FLUCTUATION_MIN_SIDE_DAYS,
    FLUCTUATION_NET_Z_LIMIT,
    HIGHER_IS_BETTER,
    LABEL_SEVERITY,
    LOWER_IS_BETTER,
    OUT_OF_BASELINE_ABS_Z,
    OVERALL_DIMENSION_CODE,
    SLOPE_CONTRAST_Z,
    TOWARD_TARGET,
    TREND_RULE_VERSION,
    TREND_WINDOWS,
)
from app.analytics.baselines import BaselineComputation, compute_baseline
from app.analytics.metrics import METRICS, is_plausible, required_valid_days
from app.models.daily_metric import DailyMetric
from app.models.health_assessment import HealthAssessment

STATUS_LABELS = {
    "stable": "稳定",
    "attention": "值得关注",
    "insufficient_data": "数据不足",
}
CAVEATS = (
    "仅描述个人数据的统计趋势，不构成医疗建议。",
    "不推断因果关系；维度是多指标描述性汇总，不是医学评分。",
)


@dataclass(slots=True)
class ValueSet:
    values: list[tuple[date, float]]
    raw_days: int
    excluded_days: int
    calendar_days: int
    valid_days: int
    sample_count: int
    median: float | None
    mean: float | None
    q1: float | None
    q3: float | None
    low: float | None
    high: float | None


@dataclass(slots=True)
class AssessmentRebuildResult:
    total_rows: int
    metric_rows: int
    dimension_rows: int
    overall_rows: int
    per_window: dict[str, dict]


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return float(values[0])
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lo = int(position)
    hi = min(lo + 1, len(ordered) - 1)
    weight = position - lo
    return float(ordered[lo] * (1 - weight) + ordered[hi] * weight)


def _collect_values(
    session: Session, metric: str, start: date, end: date
) -> ValueSet:
    definition = METRICS[metric]
    rows = list(
        session.scalars(
            select(DailyMetric)
            .where(
                DailyMetric.metric == metric,
                DailyMetric.local_date >= start,
                DailyMetric.local_date <= end,
            )
            .order_by(DailyMetric.local_date)
        )
    )
    values: list[tuple[date, float]] = []
    excluded = 0
    sample_count = 0
    for row in rows:
        value = getattr(row, definition.value_field)
        if value is None or row.sample_count <= 0 or not is_plausible(definition, float(value)):
            excluded += 1
            continue
        values.append((row.local_date, float(value)))
        sample_count += int(row.sample_count)
    numbers = [value for _day, value in values]
    return ValueSet(
        values=values,
        raw_days=len(rows),
        excluded_days=excluded,
        calendar_days=(end - start).days + 1,
        valid_days=len(values),
        sample_count=sample_count,
        median=float(statistics.median(numbers)) if numbers else None,
        mean=statistics.mean(numbers) if numbers else None,
        q1=_percentile(numbers, 0.25),
        q3=_percentile(numbers, 0.75),
        low=min(numbers) if numbers else None,
        high=max(numbers) if numbers else None,
    )


def _theil_sen_slope(values: list[tuple[date, float]]) -> float | None:
    """Median pairwise slope (per calendar day), robust to single-day spikes."""

    if len(values) < 2:
        return None
    slopes: list[float] = []
    for index, (first_date, first_value) in enumerate(values):
        for second_date, second_value in values[index + 1 :]:
            day_gap = (second_date - first_date).days
            if day_gap > 0:
                slopes.append((second_value - first_value) / day_gap)
    return float(statistics.median(slopes)) if slopes else None


def _consecutive_side(
    values: list[tuple[date, float]], threshold: float, start: date, end: date
) -> tuple[int, int]:
    """Latest contiguous valid-day run above/below the reference median."""

    by_date = dict(values)
    above = 0
    below = 0
    day = end
    while day >= start and day in by_date:
        if by_date[day] > threshold:
            above += 1
        elif by_date[day] < threshold:
            below += 1
        else:
            break
        day -= timedelta(days=1)
    return above, below


def _sign_changes(values: list[tuple[date, float]]) -> int:
    changes = 0
    previous_sign = 0
    for (_first_date, first_value), (_second_date, second_value) in zip(values, values[1:]):
        difference = second_value - first_value
        sign = 1 if difference > 0 else -1 if difference < 0 else 0
        if sign and previous_sign and sign != previous_sign:
            changes += 1
        if sign:
            previous_sign = sign
    return changes


def _distance_to_target(value: float | None, low: float | None, high: float | None) -> float | None:
    if value is None or low is None or high is None:
        return None
    if value < low:
        return float(low - value)
    if value > high:
        return float(value - high)
    return 0.0


def _value_set_evidence(values: ValueSet) -> dict:
    return {
        "calendar_days": values.calendar_days,
        "valid_days": values.valid_days,
        "raw_daily_rows": values.raw_days,
        "excluded_days": values.excluded_days,
        "sample_count": values.sample_count,
        "coverage_ratio": (values.valid_days / values.calendar_days) if values.calendar_days else 0.0,
        "daily_value": {
            "median": values.median,
            "mean": values.mean,
            "q1": values.q1,
            "q3": values.q3,
            "min": values.low,
            "max": values.high,
        },
        "values": [[day.isoformat(), value] for day, value in values.values],
    }


def _baseline_evidence(baseline: BaselineComputation | None) -> dict | None:
    if baseline is None:
        return None
    return {
        "window": baseline.window,
        "window_start": baseline.window_start.isoformat(),
        "window_end": baseline.window_end.isoformat(),
        "window_days": baseline.window_days,
        "valid_day_count": baseline.valid_day_count,
        "sample_count": baseline.sample_count,
        "center_value": baseline.center_value,
        "p25": baseline.dispersion_low,
        "p75": baseline.dispersion_high,
        "minimum_valid_days": baseline.minimum_valid_days,
        "sufficient": baseline.sufficient,
        "excluded_day_count": baseline.excluded_day_count,
        "algorithm_version": baseline.algorithm_version,
    }


def _direction_change_z(
    direction: str,
    current: float | None,
    reference: float | None,
    scale: float | None,
    target_low: float | None,
    target_high: float | None,
) -> float | None:
    if current is None or reference is None or scale is None or scale <= 0:
        return None
    if direction == HIGHER_IS_BETTER:
        return (current - reference) / scale
    if direction == LOWER_IS_BETTER:
        return -(current - reference) / scale
    if direction == TOWARD_TARGET:
        current_distance = _distance_to_target(current, target_low, target_high)
        reference_distance = _distance_to_target(reference, target_low, target_high)
        if current_distance is None or reference_distance is None:
            return None
        return (reference_distance - current_distance) / scale
    return None


def _fluctuation_signal(
    *,
    current: ValueSet,
    reference_median: float | None,
    baseline_center: float | None,
    scale: float | None,
    slope_per_day: float | None,
    window_days: int,
) -> dict:
    """Compute the two fluctuation guards.  Uses current-window daily values."""

    if (
        current.median is None
        or reference_median is None
        or baseline_center is None
        or scale is None
        or scale <= 0
    ):
        return {"evaluated": False, "fluctuating": False}
    z_values = [(value - baseline_center) / scale for _day, value in current.values]
    high_days = sum(1 for value in z_values if value >= FLUCTUATION_HIGH_Z)
    low_days = sum(1 for value in z_values if value <= -FLUCTUATION_HIGH_Z)
    balance_ratio = (
        min(high_days, low_days) / max(high_days, low_days)
        if max(high_days, low_days) > 0
        else 0.0
    )
    both_sides = (
        high_days >= FLUCTUATION_MIN_SIDE_DAYS
        and low_days >= FLUCTUATION_MIN_SIDE_DAYS
        and balance_ratio >= FLUCTUATION_BALANCE_RATIO
    )
    net_z = (current.median - reference_median) / scale
    slope_over_window_z = (
        slope_per_day * (window_days - 1) / scale if slope_per_day is not None else None
    )
    opposite_slope = False
    if slope_over_window_z is not None:
        opposite_slope = (
            net_z * slope_over_window_z < 0
            and abs(slope_over_window_z) >= SLOPE_CONTRAST_Z
            and abs(net_z) >= DIRECTION_CHANGE_Z
        )
    fluctuating = (
        (both_sides and abs(net_z) < FLUCTUATION_NET_Z_LIMIT) or opposite_slope
    )
    return {
        "evaluated": True,
        "high_day_count": high_days,
        "low_day_count": low_days,
        "both_sides": both_sides,
        "balance_ratio": balance_ratio,
        "balance_ratio_threshold": FLUCTUATION_BALANCE_RATIO,
        "net_z": net_z,
        "slope_over_window_z": slope_over_window_z,
        "opposite_slope": opposite_slope,
        "fluctuating": fluctuating,
    }


def _latest_daily_date(session: Session) -> date | None:
    return session.scalar(select(DailyMetric.local_date).order_by(DailyMetric.local_date.desc()).limit(1))


def assess_metric(
    session: Session,
    metric: str,
    window: str,
    *,
    end_date: date | None = None,
) -> HealthAssessment:
    """Build one metric assessment row (not yet added to the session).

    ``end_date`` is the current period end.  If omitted the latest global
    daily_metrics date is used.  The reference window is the immediately
    preceding window of the same length; the baseline is all personal history
    strictly before the current window.
    """

    if metric not in METRICS:
        raise ValueError(f"Unknown metric: {metric}")
    if window not in TREND_WINDOWS:
        raise ValueError(f"Unsupported trend window: {window}")
    rule = ASSESSMENT_RULES[metric]
    definition = METRICS[metric]
    days = int(window)
    end = end_date if end_date is not None else _latest_daily_date(session)
    if end is None:
        raise ValueError("No daily metrics available for assessment")
    current_start = end - timedelta(days=days - 1)
    reference_end = current_start - timedelta(days=1)
    reference_start = reference_end - timedelta(days=days - 1)

    current = _collect_values(session, metric, current_start, end)
    reference = _collect_values(session, metric, reference_start, reference_end)
    baseline = compute_baseline(session, metric, "all", end_date=reference_end)

    current_min = required_valid_days(metric, window)
    reasons: list[str] = []
    if current.valid_days < current_min:
        reasons.append(f"current_valid_days<{current_min}")
    if reference.valid_days < current_min:
        reasons.append(f"reference_valid_days<{current_min}")
    if baseline is None:
        reasons.append("no_baseline_history")
    elif not baseline.sufficient:
        reasons.append(f"baseline_valid_days<{baseline.minimum_valid_days}")

    scale: float | None = None
    if baseline is not None and baseline.center_value is not None:
        iqr = (baseline.dispersion_high or 0.0) - (baseline.dispersion_low or 0.0)
        scale = max(iqr / 1.349, rule.min_scale)
    deviation = (
        (current.median - baseline.center_value) / scale
        if current.median is not None
        and baseline is not None
        and baseline.center_value is not None
        and scale is not None
        else None
    )
    direction_change_z = _direction_change_z(
        rule.direction,
        current.median,
        reference.median,
        scale,
        rule.target_low,
        rule.target_high,
    )
    slope_per_day = _theil_sen_slope(current.values)
    fluctuation = _fluctuation_signal(
        current=current,
        reference_median=reference.median,
        baseline_center=baseline.center_value if baseline else None,
        scale=scale,
        slope_per_day=slope_per_day,
        window_days=days,
    )
    out_of_baseline = (
        deviation is not None and abs(deviation) >= OUT_OF_BASELINE_ABS_Z
    )
    sufficient = not reasons

    if not sufficient:
        trend_label = "insufficient_data"
    elif out_of_baseline:
        trend_label = "out_of_baseline"
    elif fluctuation.get("fluctuating"):
        trend_label = "fluctuating"
    elif direction_change_z is not None and direction_change_z >= DIRECTION_CHANGE_Z:
        trend_label = "improving"
    elif direction_change_z is not None and direction_change_z <= -DIRECTION_CHANGE_Z:
        trend_label = "declining"
    else:
        trend_label = "stable"

    consecutive_above = 0
    consecutive_below = 0
    if reference.median is not None:
        consecutive_above, consecutive_below = _consecutive_side(
            current.values, reference.median, current_start, end
        )
    ma7_current = (
        statistics.mean(value for _day, value in current.values[-7:])
        if current.values
        else None
    )
    ma7_reference = (
        statistics.mean(value for _day, value in reference.values[-7:])
        if reference.values
        else None
    )

    evidence = {
        "rule_version": TREND_RULE_VERSION,
        "metric": metric,
        "window": window,
        "period_start": current_start.isoformat(),
        "period_end": end.isoformat(),
        "reference_period_start": reference_start.isoformat(),
        "reference_period_end": reference_end.isoformat(),
        "baseline_period_start": baseline.window_start.isoformat() if baseline else None,
        "baseline_period_end": reference_end.isoformat(),
        "unit": definition.unit,
        "direction": rule.direction,
        "target_low": rule.target_low,
        "target_high": rule.target_high,
        "direction_note": rule.note,
        "current": _value_set_evidence(current),
        "reference": _value_set_evidence(reference),
        "baseline": _baseline_evidence(baseline),
        "deviation": {
            "value": deviation,
            "scale": scale,
            "iqr_floor": rule.min_scale,
            "out_of_baseline_abs_z": OUT_OF_BASELINE_ABS_Z,
            "out_of_baseline": out_of_baseline,
        },
        "trend": {
            "direction_change_z": direction_change_z,
            "direction_change_z_threshold": DIRECTION_CHANGE_Z,
            "slope_per_day": slope_per_day,
            "slope_over_window_z": (
                slope_per_day * (days - 1) / scale
                if slope_per_day is not None and scale
                else None
            ),
            "moving_average_7_current": ma7_current,
            "moving_average_7_reference": ma7_reference,
            "consecutive_days_above_reference": consecutive_above,
            "consecutive_days_below_reference": consecutive_below,
            "sign_changes": _sign_changes(current.values),
            "fluctuation": fluctuation,
        },
        "data_sufficiency": {
            "sufficient": sufficient,
            "reasons": reasons,
            "current_valid_days": current.valid_days,
            "reference_valid_days": reference.valid_days,
            "minimum_valid_days": current_min,
            "baseline_valid_days": baseline.valid_day_count if baseline else 0,
            "baseline_minimum_valid_days": baseline.minimum_valid_days if baseline else None,
            "current_coverage_ratio": (current.valid_days / current.calendar_days) if current.calendar_days else 0.0,
        },
        "caveats": list(CAVEATS),
    }
    return HealthAssessment(
        dimension=DIMENSION_BY_METRIC[metric].code,
        metric=metric,
        period_start=current_start,
        period_end=end,
        current_period_value=current.median,
        reference_period_value=reference.median,
        trend_label=trend_label,
        deviation=deviation,
        data_sufficiency="sufficient" if sufficient else "insufficient",
        rule_version=TREND_RULE_VERSION,
        evidence_json=evidence,
    )


def aggregate_labels(labels: Iterable[str]) -> str:
    """Worst important label wins; missing data is not hidden by stability."""

    label_set = set(labels)
    for label in DIMENSION_LABEL_PRIORITY:
        if label in label_set:
            return label
    return "stable"


def _label_for_members(members: list[HealthAssessment]) -> str:
    return aggregate_labels(member.trend_label for member in members)


def _data_sufficiency_for_members(members: list[HealthAssessment]) -> str:
    sufficient = sum(1 for member in members if member.data_sufficiency == "sufficient")
    if sufficient == len(members):
        return "sufficient"
    if sufficient == 0:
        return "insufficient"
    return "partial"


def status_code(label: str) -> str:
    if label in ATTENTION_LABELS:
        return "attention"
    if label == "insufficient_data":
        return "insufficient_data"
    return "stable"


_status_code = status_code


def _summary_for_labels(
    *,
    window: str,
    members: list[HealthAssessment],
    label: str,
    attention_names: list[str],
    missing_names: list[str],
) -> str:
    total = len(members)
    status = _status_code(label)
    status_label = STATUS_LABELS[status]
    if status == "insufficient_data":
        return (
            f"{window} 天窗口：{status_label}。{total} 项指标中 {len(missing_names)} 项数据不足，"
            "暂不形成总体趋势判断。"
        )
    if status == "attention":
        names = "、".join(attention_names[:4])
        suffix = "等" if len(attention_names) > 4 else ""
        return (
            f"{window} 天窗口：{status_label}。{total} 项中 {len(attention_names)} 项偏离个人基线或持续变化："
            f"{names}{suffix}；其余指标见逐项证据。"
        )
    if label == "improving":
        return f"{window} 天窗口：{status_label}。{total} 项指标中有改善方向，其余稳定。"
    if missing_names:
        return (
            f"{window} 天窗口：{status_label}。{total} 项中 {len(missing_names)} 项数据不足，"
            "其余方向稳定；逐项数据见证据。"
        )
    return f"{window} 天窗口：{status_label}。{total} 项指标处于个人基线相关范围或改善方向。"


def build_dimension_assessment(
    window: str,
    members: list[HealthAssessment],
    *,
    period_start: date,
    period_end: date,
) -> HealthAssessment:
    dimension = DIMENSION_BY_METRIC[members[0].metric]
    label = _label_for_members(members)
    labels = Counter(member.trend_label for member in members)
    attention = [member for member in members if member.trend_label in ATTENTION_LABELS]
    missing = [member for member in members if member.data_sufficiency != "sufficient"]
    attention_names = [METRICS[member.metric].label for member in attention]
    missing_names = [METRICS[member.metric].label for member in missing]
    deviations = [abs(member.deviation) for member in members if member.deviation is not None]
    evidence = {
        "rule_version": TREND_RULE_VERSION,
        "window": window,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "dimension": dimension.code,
        "dimension_label": dimension.label,
        "trend_label": label,
        "status": _status_code(label),
        "status_label": STATUS_LABELS[_status_code(label)],
        "label_counts": dict(labels),
        "attention_metrics": [member.metric for member in attention],
        "insufficient_metrics": [member.metric for member in missing],
        "members": [
            {
                "metric": member.metric,
                "label": member.trend_label,
                "data_sufficiency": member.data_sufficiency,
                "deviation": member.deviation,
                "current_period_value": member.current_period_value,
                "reference_period_value": member.reference_period_value,
                "valid_days": member.evidence_json.get("current", {}).get("valid_days"),
                "unit": METRICS[member.metric].unit,
            }
            for member in members
        ],
        "aggregation": {
            "label_priority": list(DIMENSION_LABEL_PRIORITY),
            "rule": "worst important label wins; insufficient data is not hidden; no numeric score",
        },
        "summary": _summary_for_labels(
            window=window,
            members=members,
            label=label,
            attention_names=attention_names,
            missing_names=missing_names,
        ),
        "caveats": list(CAVEATS),
    }
    return HealthAssessment(
        dimension=dimension.code,
        metric=None,
        period_start=period_start,
        period_end=period_end,
        current_period_value=None,
        reference_period_value=None,
        trend_label=label,
        deviation=max(deviations) if deviations else None,
        data_sufficiency=_data_sufficiency_for_members(members),
        rule_version=TREND_RULE_VERSION,
        evidence_json=evidence,
    )


def _top_changes(metric_rows: list[HealthAssessment]) -> list[dict]:
    ordered = sorted(
        metric_rows,
        key=lambda row: (
            LABEL_SEVERITY.get(row.trend_label, -1),
            abs(row.deviation) if row.deviation is not None else -1,
            row.metric or "",
        ),
        reverse=True,
    )
    return [
        {
            "metric": row.metric,
            "label": row.trend_label,
            "deviation": row.deviation,
            "current_period_value": row.current_period_value,
            "reference_period_value": row.reference_period_value,
            "unit": METRICS[row.metric].unit,
        }
        for row in ordered
        if row.trend_label in ATTENTION_LABELS or row.trend_label == "improving"
    ][:3]


def build_overall_assessment(
    window: str,
    metric_rows: list[HealthAssessment],
    dimension_rows: list[HealthAssessment],
) -> HealthAssessment:
    label = _label_for_members(metric_rows)
    labels = Counter(row.trend_label for row in metric_rows)
    attention = [row for row in metric_rows if row.trend_label in ATTENTION_LABELS]
    missing = [row for row in metric_rows if row.data_sufficiency != "sufficient"]
    successful = [row for row in metric_rows if row.data_sufficiency == "sufficient"]
    status = _status_code(label)
    attention_names = [METRICS[row.metric].label for row in attention]
    missing_names = [METRICS[row.metric].label for row in missing]
    top_changes = _top_changes(metric_rows)
    dimension_status_counts = Counter(row.evidence_json.get("status") for row in dimension_rows)
    deviations = [abs(row.deviation) for row in metric_rows if row.deviation is not None]
    evidence = {
        "rule_version": TREND_RULE_VERSION,
        "window": window,
        "period_start": metric_rows[0].period_start.isoformat(),
        "period_end": metric_rows[0].period_end.isoformat(),
        "overall_status": status,
        "overall_status_label": STATUS_LABELS[status],
        "overall_trend_label": label,
        "summary": _summary_for_labels(
            window=window,
            members=metric_rows,
            label=label,
            attention_names=attention_names,
            missing_names=missing_names,
        ),
        "label_counts": dict(labels),
        "attention_metrics": [row.metric for row in attention],
        "insufficient_metrics": [row.metric for row in missing],
        "data_quality": {
            "total_metrics": len(metric_rows),
            "sufficient_metrics": len(successful),
            "insufficient_metrics": len(missing),
            "attention_metrics": len(attention),
            "dimension_status_counts": dict(dimension_status_counts),
        },
        "top_changes": top_changes,
        "dimensions": [
            {
                "dimension": row.dimension,
                "label": row.evidence_json.get("dimension_label"),
                "trend_label": row.trend_label,
                "status": row.evidence_json.get("status"),
                "status_label": row.evidence_json.get("status_label"),
                "data_sufficiency": row.data_sufficiency,
            }
            for row in dimension_rows
        ],
        "aggregation": {
            "label_priority": list(DIMENSION_LABEL_PRIORITY),
            "rule": "per-metric evidence remains in dimension rows; no 0-100 health score",
        },
        "caveats": list(CAVEATS),
    }
    return HealthAssessment(
        dimension=OVERALL_DIMENSION_CODE,
        metric=None,
        period_start=metric_rows[0].period_start,
        period_end=metric_rows[0].period_end,
        current_period_value=None,
        reference_period_value=None,
        trend_label=label,
        deviation=max(deviations) if deviations else None,
        data_sufficiency=_data_sufficiency_for_members(metric_rows),
        rule_version=TREND_RULE_VERSION,
        evidence_json=evidence,
    )


def rebuild_assessments(
    session: Session,
    *,
    end_date: date | None = None,
    windows: tuple[str, ...] = TREND_WINDOWS,
) -> AssessmentRebuildResult:
    """Replace current-version assessment rows (metric, dimension, overall)."""

    end = end_date if end_date is not None else _latest_daily_date(session)
    session.execute(
        delete(HealthAssessment).where(HealthAssessment.rule_version == TREND_RULE_VERSION)
    )
    if end is None:
        return AssessmentRebuildResult(0, 0, 0, 0, {})

    all_rows: list[HealthAssessment] = []
    per_window: dict[str, dict] = {}
    for window in windows:
        if window not in TREND_WINDOWS:
            raise ValueError(f"Unsupported trend window: {window}")
        days = int(window)
        period_start = end - timedelta(days=days - 1)
        metric_rows = [
            assess_metric(session, metric, window, end_date=end) for metric in METRICS
        ]
        session.add_all(metric_rows)
        rows_by_metric = {row.metric: row for row in metric_rows}
        dimension_rows = [
            build_dimension_assessment(
                window,
                [rows_by_metric[metric] for metric in dimension.metrics],
                period_start=period_start,
                period_end=end,
            )
            for dimension in DIMENSION_DEFS
        ]
        session.add_all(dimension_rows)
        overall = build_overall_assessment(window, metric_rows, dimension_rows)
        session.add(overall)
        all_rows.extend(metric_rows)
        all_rows.extend(dimension_rows)
        all_rows.append(overall)
        per_window[window] = {
            "metric_rows": len(metric_rows),
            "dimension_rows": len(dimension_rows),
            "overall_rows": 1,
            "label_counts": dict(Counter(row.trend_label for row in metric_rows)),
            "overall_label": overall.trend_label,
            "overall_status": overall.evidence_json["overall_status"],
            "top_changes": overall.evidence_json["top_changes"],
        }
    session.flush()
    return AssessmentRebuildResult(
        total_rows=len(all_rows),
        metric_rows=sum(item["metric_rows"] for item in per_window.values()),
        dimension_rows=sum(item["dimension_rows"] for item in per_window.values()),
        overall_rows=sum(item["overall_rows"] for item in per_window.values()),
        per_window=per_window,
    )


def _latest_end(session: Session) -> date | None:
    return session.scalar(
        select(HealthAssessment.period_end)
        .where(HealthAssessment.rule_version == TREND_RULE_VERSION)
        .order_by(HealthAssessment.period_end.desc())
        .limit(1)
    )


def latest_metric_assessment(
    session: Session, metric: str, window: str
) -> HealthAssessment | None:
    end = _latest_end(session)
    if end is None or window not in TREND_WINDOWS:
        return None
    start = end - timedelta(days=int(window) - 1)
    return session.scalar(
        select(HealthAssessment)
        .where(
            HealthAssessment.rule_version == TREND_RULE_VERSION,
            HealthAssessment.metric == metric,
            HealthAssessment.period_start == start,
            HealthAssessment.period_end == end,
        )
        .order_by(HealthAssessment.id.desc())
        .limit(1)
    )


def latest_snapshot(
    session: Session, window: str
) -> tuple[HealthAssessment | None, list[HealthAssessment], list[HealthAssessment]]:
    """Return (overall, dimension rows, metric rows) for the latest snapshot."""

    end = _latest_end(session)
    if end is None or window not in TREND_WINDOWS:
        return None, [], []
    start = end - timedelta(days=int(window) - 1)
    rows = list(
        session.scalars(
            select(HealthAssessment)
            .where(
                HealthAssessment.rule_version == TREND_RULE_VERSION,
                HealthAssessment.period_start == start,
                HealthAssessment.period_end == end,
            )
            .order_by(HealthAssessment.id)
        )
    )
    overall = next(
        (row for row in rows if row.dimension == OVERALL_DIMENSION_CODE and row.metric is None),
        None,
    )
    dimensions = [row for row in rows if row.metric is None and row.dimension != OVERALL_DIMENSION_CODE]
    metrics = [row for row in rows if row.metric is not None]
    return overall, dimensions, metrics


def latest_dimension_assessment(
    session: Session, dimension: str, window: str
) -> tuple[HealthAssessment | None, list[HealthAssessment]]:
    overall, dimensions, metrics = latest_snapshot(session, window)
    row = next((item for item in dimensions if item.dimension == dimension), None)
    if row is None:
        return None, []
    return row, [metric for metric in metrics if metric.dimension == dimension]
