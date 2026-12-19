"""Read-side payload builders for the V3.0 four-dimension API."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.metrics import METRICS, required_valid_days
from app.analytics.scoring.config import all_factors, factor_by_key, load_rules
from app.analytics.scoring.engine import _percentile
from app.models.daily_metric import DailyMetric
from app.models.health_assessment import HealthAssessment
from app.models.health_sample import HealthSample
from app.models.v3_assessment import AssessmentRun, DimensionAssessment, FactorAssessment

TREND_LABEL_CN = {
    "improving": "改善", "stable": "稳定", "declining": "走弱",
    "fluctuating": "波动", "out_of_baseline": "超出个人基线", "insufficient_data": "数据不足",
}
LONGEVITY_GROUPS = [
    {"key": "heart_recovery", "label": "心率与恢复", "metrics": ["heart_rate", "resting_heart_rate", "hrv_sdnn", "respiratory_rate", "oxygen_saturation", "wrist_temperature"]},
    {"key": "sleep", "label": "睡眠", "metrics": ["sleep_total", "sleep_core", "sleep_deep", "sleep_rem", "sleep_awake", "sleep_inbed"]},
    {"key": "daily_activity", "label": "日常活动", "metrics": ["steps", "active_energy", "stand_hours", "walking_speed"]},
    {"key": "exercise_fitness", "label": "运动与体能", "metrics": ["exercise_time", "workout_count", "workout_duration", "workout_distance", "vo2max"]},
    {"key": "environment", "label": "环境暴露", "metrics": ["environmental_audio", "headphone_audio"]},
    {"key": "other", "label": "其他可用指标", "metrics": ["sleeping_breathing_disturbances"]},
]
ANNUAL_METRICS = ["workout_count", "vo2max", "resting_heart_rate", "hrv_sdnn"]
COMPARABILITY_NOTES = {
    "wrist_temperature": ("partially_comparable", "腕温只有 S11 阶段数据（2026-08-30 起）；之前没有腕温，不做跨设备比较，也不补 0。"),
    "oxygen_saturation": ("partially_comparable", "血氧只在 2026-08-29 后有记录（110 天，主要为 S11 阶段）；不将旧期缺失当 0。"),
    "sleeping_breathing_disturbances": ("partially_comparable", "睡眠呼吸紊乱只有 2026-11-07 后的 39 天数据；稀疏，仅展示。"),
}


def latest_run(session: Session) -> AssessmentRun | None:
    return session.scalars(
        select(AssessmentRun).order_by(AssessmentRun.evaluation_date.desc(), AssessmentRun.id.desc()).limit(1)
    ).first()


def _evaluation(run: AssessmentRun) -> dict[str, Any]:
    summary = run.summary_json or {}
    return {
        "run_id": run.id, "evaluation_date": run.evaluation_date,
        "period_start": run.period_start, "period_end": run.period_end,
        "algorithm_version": run.algorithm_version, "rule_version": run.rule_version,
        "overall_score": run.overall_score, "overall_rating": run.overall_rating,
        "overall_status": run.status, "valid_dimension_count": run.valid_dimension_count,
        "valid_dimension_weight": run.valid_dimension_weight, "data_coverage": run.data_coverage,
        "headline_base": summary.get("headline_base", ""),
        "created_at": run.created_at,
        "missing_dimensions": summary.get("missing_dimensions", []),
        "caveats": summary.get("caveats", []),
    }


def _dimension_row_dict(dim: DimensionAssessment) -> dict[str, Any]:
    rules = load_rules()
    config = next(d for d in rules["dimensions"] if d["key"] == dim.dimension_key)
    explanation = dim.explanation_json or {}
    return {
        "dimension_key": dim.dimension_key,
        "label": config["label"], "short_label": config["short_label"], "description": config.get("description", ""),
        "weight": dim.dimension_weight,
        "score": dim.score, "rating": dim.rating, "status": dim.status,
        "factor_weight_coverage": dim.factor_weight_coverage, "data_coverage": dim.data_coverage,
        "valid_factor_count": dim.valid_factor_count, "missing_factor_count": dim.missing_factor_count,
        "summary": explanation.get("summary", ""),
        "missing_factors": explanation.get("missing_factors", []),
        "caveats": explanation.get("caveats", []),
    }


def _factor_row_dict(row: FactorAssessment, run: AssessmentRun) -> dict[str, Any]:
    cfg = factor_by_key(row.factor_key) or {}
    explanation = row.explanation_json or {}
    return {
        "factor_key": row.factor_key, "factor_name": cfg.get("name", row.factor_key),
        "dimension_key": row.dimension_key, "weight": cfg.get("weight", 0),
        "unit": row.unit, "method": cfg.get("method"), "direction": cfg.get("direction"),
        "metric": cfg.get("metric"), "value_source": cfg.get("value_source"),
        "sources": cfg.get("sources"),
        "score": row.score, "rating": row.rating, "current_value": row.current_value,
        "baseline": row.baseline_json, "anchors": row.anchors_json, "coverage": row.coverage_json,
        "comparison": explanation.get("comparison"),
        "included_in_dimension": row.included_in_dimension, "exclusion_reason": row.exclusion_reason,
        "explanation_code": row.explanation_code, "explanation": explanation,
        "basis": cfg.get("basis", ""), "rule_version": row.rule_version,
        "algorithm_version": run.algorithm_version,
    }


def _dimension_context(session: Session, run: AssessmentRun, key: str) -> tuple[DimensionAssessment | None, list[FactorAssessment]]:
    dim = session.scalars(select(DimensionAssessment).where(
        DimensionAssessment.assessment_run_id == run.id, DimensionAssessment.dimension_key == key).limit(1)).first()
    factors = list(session.scalars(select(FactorAssessment).where(
        FactorAssessment.assessment_run_id == run.id, FactorAssessment.dimension_key == key).order_by(FactorAssessment.id)))
    return dim, factors


def build_overview(session: Session) -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    dims = list(session.scalars(select(DimensionAssessment).where(DimensionAssessment.assessment_run_id == run.id)))
    order = {d["key"]: i for i, d in enumerate(load_rules()["dimensions"])}
    dims.sort(key=lambda d: order.get(d.dimension_key, 99))
    evaluation = _evaluation(run)
    return {"evaluation": evaluation, "dimensions": [_dimension_row_dict(d) for d in dims]}


def build_dimension(session: Session, key: str) -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    dim, factors = _dimension_context(session, run, key)
    if dim is None:
        return None
    dim_dict = _dimension_row_dict(dim)
    return {
        "evaluation": _evaluation(run),
        "dimension": dim_dict,
        "factors": [_factor_row_dict(row, run) for row in factors],
        "caveats": dim_dict.get("caveats", []),
    }


def build_factor(session: Session, dimension_key: str, factor_key: str) -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    dim, factors = _dimension_context(session, run, dimension_key)
    if dim is None:
        return None
    row = next((r for r in factors if r.factor_key == factor_key), None)
    if row is None:
        return None
    return {
        "evaluation": _evaluation(run),
        "dimension": _dimension_row_dict(dim),
        "factor": _factor_row_dict(row, run),
    }


def _assessment_metric_rows(session: Session) -> list[HealthAssessment]:
    return list(session.scalars(select(HealthAssessment).where(HealthAssessment.metric.is_not(None))))


def _highlight_from_row(row: HealthAssessment) -> dict[str, Any]:
    evidence = row.evidence_json or {}
    trend = evidence.get("trend", {})
    current = evidence.get("current", {})
    metric = row.metric or ""
    label = row.trend_label
    valid = current.get("valid_days", 0)
    calendar = current.get("calendar_days", 0)
    reference = row.reference_period_value
    difference = (row.current_period_value - reference) if row.current_period_value is not None and reference is not None else None
    difference_percent = (difference / abs(reference) * 100.0) if difference is not None and reference else None
    consecutive = max(int(trend.get("consecutive_days_above_reference") or 0),
                      int(trend.get("consecutive_days_below_reference") or 0))
    direction = ("up" if difference > 0 else "down" if difference < 0 else "flat") if difference is not None else None
    label_cn = TREND_LABEL_CN.get(label, label)
    if label == "declining":
        why = "当前周期中位数相对参考周期走弱，且需要结合个人基线与后续变化继续观察；不是疾病风险结论。"
    elif label == "out_of_baseline":
        why = "当前中位数与个人基线偏离较大（|稳健 z|≥2.5），先排查设备/数据变化与短暂波动，不作诊断。"
    elif label == "fluctuating":
        why = "当前窗口内高低值并存，或趋势斜率与净变化冲突，方向尚不一致。"
    elif label == "improving":
        why = "当前周期中位数相对参考周期改善，继续观察是否持续。"
    else:
        why = "当前窗口没有达到‘最值得关注’的变化规则门槛。"
    return {
        "metric": metric, "metric_label": METRICS[metric].label if metric in METRICS else metric,
        "trend_label": label, "trend_label_cn": label_cn,
        "window": str(evidence.get("window", "")), "period_start": row.period_start, "period_end": row.period_end,
        "current_value": row.current_period_value, "reference_value": reference,
        "difference": round(difference, 4) if difference is not None else None,
        "difference_percent": round(difference_percent, 2) if difference_percent is not None else None,
        "unit": evidence.get("unit") or (METRICS[metric].unit if metric in METRICS else ""),
        "deviation": row.deviation, "direction": direction,
        "coverage": {"valid_days": valid, "calendar_days": calendar,
                     "ratio": round(valid / calendar, 4) if calendar else 0.0},
        "consecutive_days": consecutive,
        "consecutive_basis": ("当前周期末端相对参考中位数连续同侧天数" if consecutive else "无可用的连续同侧天数"),
        "why": why,
        "attention": label in {"out_of_baseline", "declining", "fluctuating"},
    }


def build_highlights(session: Session, window: str = "90", limit: int = 3) -> list[dict[str, Any]]:
    rows = _assessment_metric_rows(session)
    eligible = []
    for row in rows:
        evidence = row.evidence_json or {}
        if str(evidence.get("window", "")) != str(window):
            continue
        eligible.append(row)
    severity = {"out_of_baseline": 4, "declining": 3, "fluctuating": 2, "improving": 1, "stable": 0, "insufficient_data": -1}
    eligible.sort(key=lambda r: (severity.get(r.trend_label, -1), abs(r.deviation or 0)), reverse=True)
    attention = [r for r in eligible if r.trend_label in {"out_of_baseline", "declining", "fluctuating"}]
    chosen = attention[:limit]
    if len(chosen) < 2:
        for row in eligible:
            if row not in chosen:
                chosen.append(row)
            if len(chosen) >= 2:
                break
    return [_highlight_from_row(row) for row in chosen[:limit]]


def build_current_status(session: Session) -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    overview = build_overview(session)
    assert overview is not None
    evaluation = overview["evaluation"]
    highlights = build_highlights(session, "90", 3)
    headline = evaluation.get("headline_base", "")
    if highlights:
        top = highlights[0]
        headline += f" 最值得关注：{top['metric_label']}（{top['trend_label_cn']}）。"
    latest_import = session.execute(
        select(func.max(HealthSample.import_batch_id), func.max(HealthSample.local_date))
    ).one()
    first_date = session.scalar(select(func.min(DailyMetric.local_date)))
    import_batch_id = latest_import[0]
    latest_import_at = None
    latest_file = None
    if import_batch_id is not None:
        from app.models.import_batch import ImportBatch
        batch = session.get(ImportBatch, import_batch_id)
        if batch:
            latest_import_at = batch.finished_at or batch.started_at
            latest_file = batch.file_name
    data_notice = {
        "data_through": run.evaluation_date, "data_start": first_date,
        "latest_import_at": latest_import_at, "latest_import_id": import_batch_id,
        "latest_import_file": latest_file,
        "device_summary": "Apple Watch S5/S11（同一来源组）+ iPhone + 其他来源；详见健康档案。",
        "algorithm_version": run.algorithm_version, "rule_version": run.rule_version,
        "evaluation_date": run.evaluation_date,
        "missing_dimensions": evaluation.get("missing_dimensions", []),
        "caveats": evaluation.get("caveats", []),
        "grading_note": "总分 0–100 与五档评级由后端确定性规则计算；不是临床量表或医学诊断。",
    }
    return {
        "evaluation": evaluation, "headline": headline, "dimensions": overview["dimensions"],
        "top_changes": highlights, "data_notice": data_notice,
    }


def _daily_values(session: Session) -> dict[str, list[tuple[date, float]]]:
    rows = session.execute(select(DailyMetric.local_date, DailyMetric.metric, DailyMetric.value_mean, DailyMetric.value_sum)).all()
    grouped: dict[str, list[tuple[date, float]]] = {}
    for local_date, metric, mean, total in rows:
        if metric not in METRICS:
            continue
        value = mean if METRICS[metric].value_field == "value_mean" else total
        if value is not None:
            grouped.setdefault(metric, []).append((local_date, float(value)))
    for values in grouped.values():
        values.sort()
    return grouped


def build_longevity(session: Session, window: str = "90") -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    daily = _daily_values(session)
    assessment_rows = _assessment_metric_rows(session)
    by_key = {}
    for row in assessment_rows:
        ev = row.evidence_json or {}
        by_key[(row.metric, str(ev.get("window", "")))] = row
    all_values = daily
    sample_totals = dict(session.execute(select(DailyMetric.metric, func.sum(DailyMetric.sample_count)).group_by(DailyMetric.metric)).all())
    groups = []
    for group in LONGEVITY_GROUPS:
        cards = []
        for metric in group["metrics"]:
            definition = METRICS.get(metric)
            if definition is None:
                continue
            if window == "all":
                values = [v for _d, v in all_values.get(metric, [])]
                if not values:
                    continue
                start = min(d for d, _v in all_values.get(metric, []))
                end = max(d for d, _v in all_values.get(metric, []))
                ordered = sorted(values)
                current = float(statistics_median(ordered)) if ordered else None
                ref = None
                label = None
                summary = "全历史区间：仅展示长期分布，不做上一周期比较。"
                valid = len(values)
                calendar = (end - start).days + 1
                minimum = required_valid_days(metric, "all")
                sample_count = int(sample_totals.get(metric, 0))
                sparkline = [{"date": d, "value": v} for d, v in all_values.get(metric, [])]
            else:
                row = by_key.get((metric, window))
                if row is None:
                    continue
                ev = row.evidence_json or {}
                cur = ev.get("current", {})
                ref_ev = ev.get("reference", {})
                current = row.current_period_value
                ref = row.reference_period_value
                label = row.trend_label
                summary = {
                    "improving": "较上一周期改善", "declining": "较上一周期走弱",
                    "fluctuating": "当前窗口有波动", "out_of_baseline": "超出个人基线",
                    "insufficient_data": "数据不足，不作趋势判断", "stable": "与上一周期/个人基线基本稳定",
                }.get(label, "")
                valid = int(cur.get("valid_days", 0))
                calendar = int(cur.get("calendar_days", 0))
                minimum = required_valid_days(metric, window)
                sample_count = int(cur.get("sample_count", 0))
                sparkline = [{"date": d, "value": v} for d, v in (cur.get("values") or [])]
            card = {
                "metric": metric, "label": definition.label, "unit": definition.unit, "unit_label": definition.unit,
                "is_core": definition.is_core, "sparse": definition.min_valid_days > 0,
                "category": group["key"], "category_label": group["label"],
                "current_value": current, "reference_value": ref,
                "difference": round(current - ref, 4) if current is not None and ref is not None else None,
                "difference_percent": round((current - ref) / abs(ref) * 100, 2) if current is not None and ref not in (None, 0) else None,
                "trend_label": label, "trend_summary": summary,
                "sparkline": sparkline, "coverage_ratio": round(valid / calendar, 4) if calendar else 0.0,
                "valid_days": valid, "calendar_days": calendar, "minimum_valid_days": minimum,
                "sample_count": sample_count, "sufficient": valid >= minimum,
                "period_start": start if window == "all" else (by_key.get((metric, window)).period_start if by_key.get((metric, window)) else None),
                "period_end": end if window == "all" else (by_key.get((metric, window)).period_end if by_key.get((metric, window)) else None),
            }
            cards.append(card)
        groups.append({"key": group["key"], "label": group["label"], "cards": cards})
    # annual validation for V3.0 section 4.4 clues
    annual = []
    for metric in ANNUAL_METRICS:
        values = daily.get(metric, [])
        for year in (2024, 2025, 2026):
            year_values = [(d, v) for d, v in values if d.year == year]
            if not year_values:
                continue
            nums = sorted(v for _d, v in year_values)
            is_sum = metric == "workout_count"
            value = sum(nums) if is_sum else sum(nums) / len(nums)
            median = median_of(nums)
            first = min(d for d, _v in year_values)
            last = max(d for d, _v in year_values)
            annual.append({
                "metric": metric, "label": METRICS[metric].label, "year": year,
                "statistic": "sum" if is_sum else "mean", "value": round(value, 2),
                "median": round(median, 2), "valid_days": len(nums),
                "range_start": first, "range_end": last,
                "is_complete": first.month == 1 and first.day == 1 and last.month == 12 and last.day == 31,
                "unit": METRICS[metric].unit,
            })
    annual_notes = [
        "年度按 daily_metrics.local_date 的日历年分组；2024 各指标从 2024-08～10 才有记录、2026 截至 2026-12-16，均为不完整年度。",
        "workout_count 年度值=日值之和（次数）；VO2max/静息心率/HRV 年度值=日均值的年度 mean（另附 median）。",
        "V2.1 线索复算：workout_count 50→11→4 与实测一致；VO2max mean 49.07→44.60→40.14（V2.1 49.0→40.1 对应 2024→2026）；HRV mean 45.54→43.42→42.49；静息心率 mean 61.18→63.99→64.28（V2.1 2024 写 60.1，用 DB 实算 61.18）。",
        "设备切换与不完整年度不得当作身体突变；详见 health-record/devices。",
    ]
    return {
        "window": window, "evaluation_date": run.evaluation_date,
        "algorithm_version": run.algorithm_version, "rule_version": run.rule_version,
        "groups": groups, "annual_trends": annual, "annual_notes": annual_notes,
        "device_note": "Apple Watch S5/S11 合并为一个 Watch 来源组；S11 腕温仅从 2026-08-30 起；旧期缺失不补 0。",
    }


def statistics_median(sorted_values: list[float]) -> float:
    return median_of(sorted_values)


def median_of(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return float("nan")
    return float(ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2)


def build_coverage(session: Session) -> dict[str, Any] | None:
    run = latest_run(session)
    if run is None:
        return None
    latest = session.scalar(select(func.max(DailyMetric.local_date)))
    start = latest - timedelta(days=int(load_rules()["current_window_days"]) - 1)
    rows = session.execute(select(DailyMetric).where(DailyMetric.local_date >= start).order_by(DailyMetric.local_date)).scalars().all()
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.metric] = counts.get(row.metric, 0) + 1
    items = []
    for key, definition in METRICS.items():
        first, last, total = session.execute(
            select(func.min(DailyMetric.local_date), func.max(DailyMetric.local_date), func.count(DailyMetric.id))
            .where(DailyMetric.metric == key)
        ).one()
        recent = counts.get(key, 0)
        items.append({
            "metric": key, "label": definition.label, "unit": definition.unit, "is_core": definition.is_core,
            "sparse": definition.min_valid_days > 0, "first_date": first, "latest_date": last,
            "total_valid_days": total, "recent_valid_days": recent,
            "recent_window_days": int(load_rules()["current_window_days"]),
            "recent_coverage_ratio": round(recent / int(load_rules()["current_window_days"]), 4),
            "minimum_valid_days": required_valid_days(key, "30"),
            "sufficient": recent >= required_valid_days(key, "30"),
        })
    return {"as_of": latest, "window_days": int(load_rules()["current_window_days"]),
            "algorithm_version": run.algorithm_version, "rule_version": run.rule_version, "items": items}


def build_devices(session: Session) -> dict[str, Any] | None:
    rows = session.execute(
        select(HealthSample.source_name, HealthSample.device_name, HealthSample.device_hardware,
               func.count(HealthSample.id), func.min(HealthSample.local_date), func.max(HealthSample.local_date))
        .group_by(HealthSample.source_name, HealthSample.device_name, HealthSample.device_hardware)
        .order_by(func.count(HealthSample.id).desc())
    ).all()
    sources = []
    for source_name, device_name, hardware, count, first, last in rows:
        name = (source_name or "").lower()
        kind = "watch" if ("watch" in name or "iwatch" in name or "apple watch" in (device_name or "").lower()) else ("iphone" if "iphone" in name else "other")
        sources.append({"source_name": source_name, "device_name": device_name, "hardware": hardware,
                        "kind": kind, "record_count": int(count), "first_date": first, "last_date": last})
    # transitions based on hardware date ranges
    transitions = []
    hw: dict[str, dict[str, Any]] = {}
    for s in sources:
        hw_name = s["hardware"]
        if not hw_name:
            continue
        cur = hw.setdefault(hw_name, {"hardware": hw_name, "first_date": s["first_date"], "last_date": s["last_date"]})
        cur["first_date"] = min(cur["first_date"], s["first_date"])
        cur["last_date"] = max(cur["last_date"], s["last_date"])
    watches = sorted([h for h in hw.values() if h["hardware"].startswith("Watch")], key=lambda x: x["first_date"])
    if len(watches) >= 2:
        for left, right in zip(watches, watches[1:]):
            transitions.append({
                "kind": "watch", "from": left["hardware"], "to": right["hardware"],
                "from_last_date": left["last_date"], "to_first_date": right["first_date"],
                "overlap_start": max(left["first_date"], right["first_date"]) if max(left["first_date"], right["first_date"]) <= min(left["last_date"], right["last_date"]) else None,
                "overlap_end": min(left["last_date"], right["last_date"]) if max(left["first_date"], right["first_date"]) <= min(left["last_date"], right["last_date"]) else None,
                "note": "S5/S11 合并为同一 Watch 来源组；重叠期按日来源优先规则，不拆指标；设备阶段变化可能影响趋势解读。",
            })
    coverage_rows = session.execute(select(DailyMetric.metric, func.min(DailyMetric.local_date)).group_by(DailyMetric.metric)).all()
    first_by_metric = {metric: first for metric, first in coverage_rows}
    comparability = []
    for metric in METRICS:
        status, note = COMPARABILITY_NOTES.get(metric, ("comparable", "同一来源组内可比；S5/S11 均归入 Watch 来源组，不拆指标。"))
        comparability.append({"metric": metric, "status": status, "first_date": first_by_metric.get(metric), "note": note})
    return {"sources": sources, "watch_transitions": transitions, "comparability": comparability,
            "watch_device_handover_note": "Apple Watch Series5（Watch5,2）与 Series11（Watch7,18）作为同一来源组分析；设备变更窗口只作为图表注记，不作为身体变化。"}
