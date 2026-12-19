"""Read-only, allow-listed health data tools exposed to the AI layer.

The model never receives SQL, file access, raw XML, GPS, ECG or device
identifiers.  Every call is validated by a Pydantic argument model and routed
to a fixed read-only method.  Unknown tool names and extra arguments are
rejected before any query is made.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.assessment_rules import (
    ASSESSMENT_RULES,
    DIMENSION_BY_CODE,
    OVERALL_DIMENSION_CODE,
    TREND_WINDOWS,
)
from app.analytics.assessments import (
    latest_dimension_assessment,
    latest_metric_assessment,
    latest_snapshot,
)
from app.analytics.queries import get_series
from app.analytics.scoring.v3_service import build_dimension, build_overview
from app.analytics.metrics import METRICS
from app.models.health_insight import HealthInsight

Window = Literal["7", "30", "90", "365"]
TOOL_NAMES = (
    "get_metric_summary",
    "compare_periods",
    "get_health_assessment",
    "get_data_coverage",
    "get_recent_insights",
    "list_metrics",
    "get_v3_scoring",
)
# Keys deliberately never copied into an AI-visible tool result.
SENSITIVE_KEYS = {
    "metadata_json", "source_asset", "source_assets", "raw_xml", "xml", "gpx", "ecg",
    "gps", "route", "latitude", "longitude", "device_hardware", "device_software",
    "device_name", "source_name", "file_path", "raw_records", "daily_values",
}


def _coverage_percent(ratio: Any) -> float | None:
    if ratio is None:
        return None
    return round(float(ratio) * 100, 2)


STATISTIC_DEFINITIONS = {
    "current_period_value": "当前周期中位数，等同 current.median",
    "reference_period_value": "参考周期中位数，等同 reference.median",
    "difference_current_minus_reference": "两个周期中位数之差",
    "deviation_robust_z": "相对个人基线的描述性稳健偏离；不是显著性检验或 p 值",
    "direction_change_z": "方向变化统计量；不是显著性检验或 p 值",
    "coverage_ratio": "0 到 1 的覆盖比例",
    "coverage_percent": "后端换算的覆盖百分比（0 到 100）",
    "current.mean": "当前周期日均值的均值，不是中位数",
    "reference.mean": "参考周期日均值的均值，不是中位数",
}


class ToolError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class MetricWindowArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: str
    window: Window

    @field_validator("metric")
    @classmethod
    def known_metric(cls, value: str) -> str:
        if value not in METRICS:
            raise ValueError("unknown metric")
        return value


class HealthAssessmentArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dimension: str
    window: Window

    @field_validator("dimension")
    @classmethod
    def known_dimension(cls, value: str) -> str:
        if value != OVERALL_DIMENSION_CODE and value not in DIMENSION_BY_CODE:
            raise ValueError("unknown dimension")
        return value


class V3ScoringArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dimension: Literal["overall", "recovery", "exercise", "behavior", "stress"] = "overall"


class RecentInsightsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=5, ge=1, le=10)


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _metric_window_schema(description: str) -> dict:
    return {
        "type": "object",
        "properties": {
            "metric": {
                "type": "string",
                "enum": list(METRICS),
                "description": "Metric key from list_metrics.",
            },
            "window": {"type": "string", "enum": list(TREND_WINDOWS), "description": "7/30/90/365 days."},
        },
        "required": ["metric", "window"],
        "additionalProperties": False,
        "description": description,
    }


def _tool(name: str, description: str, parameters: dict) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


class HealthToolRegistry:
    """A fixed read-only registry backed by the local SQLite session."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def tool_specs(self) -> list[dict]:
        return [
            _tool("list_metrics", "List supported personal-health metrics and direction metadata.", {
                "type": "object", "properties": {}, "additionalProperties": False,
            }),
            _tool(
                "get_metric_summary",
                "Read the current/reference/baseline summary and trend label for one metric.",
                _metric_window_schema("Validated metric + window summary."),
            ),
            _tool(
                "compare_periods",
                "Compare the current window with the immediately preceding window for one metric.",
                _metric_window_schema("Current vs previous period comparison."),
            ),
            _tool(
                "get_health_assessment",
                "Read an overall or dimension assessment (heart/sleep/fitness/activity/vitality/overall).",
                {
                    "type": "object",
                    "properties": {
                        "dimension": {
                            "type": "string",
                            "enum": ["heart", "sleep", "fitness", "activity", "vitality", "overall"],
                        },
                        "window": {"type": "string", "enum": list(TREND_WINDOWS)},
                    },
                    "required": ["dimension", "window"],
                    "additionalProperties": False,
                },
            ),
            _tool(
                "get_data_coverage",
                "Read calendar days, valid days, coverage and sample count for a metric/window.",
                _metric_window_schema("Coverage and sufficiency of a metric window."),
            ),
            _tool(
                "get_v3_scoring",
                "Read the V3.0 four-dimension score snapshot (recovery/exercise/behavior/stress or overall), including scores, ratings, coverage, valid weights, exclusion reasons and explanations. Never calculate scores yourself.",
                {
                    "type": "object",
                    "properties": {"dimension": {"type": "string", "enum": ["overall", "recovery", "exercise", "behavior", "stress"], "default": "overall"}},
                    "additionalProperties": False,
                },
            ),
            _tool(
                "get_recent_insights",
                "Read the most recent successful AI insights (no raw health records).",
                {
                    "type": "object",
                    "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 10}},
                    "additionalProperties": False,
                },
            ),
        ]

    def call(self, name: str, arguments: str | dict | None) -> dict:
        if name not in TOOL_NAMES:
            raise ToolError("tool_not_allowed", "Tool is not in the backend allow-list.")
        if arguments is None:
            raw_arguments: Any = {}
        elif isinstance(arguments, str):
            try:
                raw_arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise ToolError("tool_invalid_arguments", "Tool arguments are not valid JSON.") from exc
        elif isinstance(arguments, dict):
            raw_arguments = arguments
        else:
            raise ToolError("tool_invalid_arguments", "Tool arguments must be an object.")
        if not isinstance(raw_arguments, dict):
            raise ToolError("tool_invalid_arguments", "Tool arguments must be an object.")
        try:
            if name in {"get_metric_summary", "compare_periods", "get_data_coverage"}:
                args = MetricWindowArgs.model_validate(raw_arguments)
                if name == "get_metric_summary":
                    result = self.get_metric_summary(args.metric, args.window)
                elif name == "compare_periods":
                    result = self.compare_periods(args.metric, args.window)
                else:
                    result = self.get_data_coverage(args.metric, args.window)
            elif name == "get_health_assessment":
                args = HealthAssessmentArgs.model_validate(raw_arguments)
                result = self.get_health_assessment(args.dimension, args.window)
            elif name == "get_v3_scoring":
                args = V3ScoringArgs.model_validate(raw_arguments)
                result = self.get_v3_scoring(args.dimension)
            elif name == "get_recent_insights":
                args = RecentInsightsArgs.model_validate(raw_arguments)
                result = self.get_recent_insights(args.limit)
            else:
                EmptyArgs.model_validate(raw_arguments)
                result = self.list_metrics()
        except Exception as exc:
            if isinstance(exc, ToolError):
                raise
            from pydantic import ValidationError

            if isinstance(exc, ValidationError):
                raise ToolError("tool_invalid_arguments", "Tool arguments failed validation.") from exc
            raise ToolError("tool_error", "Read-only health tool failed.") from exc
        assert_safe_payload(result)
        return result

    def list_metrics(self) -> dict:
        return {
            "metrics": [
                {
                    "key": key,
                    "label": definition.label,
                    "unit": definition.unit,
                    "is_core": definition.is_core,
                    "direction": ASSESSMENT_RULES[key].direction,
                    "target_low": ASSESSMENT_RULES[key].target_low,
                    "target_high": ASSESSMENT_RULES[key].target_high,
                }
                for key, definition in METRICS.items()
            ],
            "total": len(METRICS),
        }

    def _metric_common(self, row, metric: str, window: str) -> dict:
        evidence = row.evidence_json
        current = evidence.get("current", {})
        reference = evidence.get("reference", {})
        baseline = evidence.get("baseline") or {}
        trend = evidence.get("trend", {})
        deviation = evidence.get("deviation", {})
        return {
            "found": True,
            "metric": metric,
            "label": METRICS[metric].label,
            "unit": evidence.get("unit", METRICS[metric].unit),
            "window": window,
            "period_start": row.period_start.isoformat(),
            "period_end": row.period_end.isoformat(),
            "reference_period_start": evidence.get("reference_period_start"),
            "reference_period_end": evidence.get("reference_period_end"),
            "baseline_period_start": evidence.get("baseline_period_start"),
            "baseline_period_end": evidence.get("baseline_period_end"),
            "trend_label": row.trend_label,
            "data_sufficiency": row.data_sufficiency,
            "data_sufficiency_reasons": evidence.get("data_sufficiency", {}).get("reasons", []),
            "direction": evidence.get("direction"),
            "target_low": evidence.get("target_low"),
            "target_high": evidence.get("target_high"),
            "current_period_value": row.current_period_value,
            "reference_period_value": row.reference_period_value,
            "difference_current_minus_reference": (
                row.current_period_value - row.reference_period_value
                if row.current_period_value is not None and row.reference_period_value is not None
                else None
            ),
            "deviation_robust_z": row.deviation,
            "direction_change_z": trend.get("direction_change_z"),
            "out_of_baseline": deviation.get("out_of_baseline"),
            "thresholds": {
                "out_of_baseline_abs_z": deviation.get("out_of_baseline_abs_z"),
                "direction_change_z": trend.get("direction_change_z_threshold"),
            },
            "current": {
                "valid_days": current.get("valid_days"),
                "coverage_ratio": current.get("coverage_ratio"),
                "coverage_percent": _coverage_percent(current.get("coverage_ratio")),
                "sample_count": current.get("sample_count"),
                "mean": current.get("daily_value", {}).get("mean"),
                "median": current.get("daily_value", {}).get("median"),
                "q1": current.get("daily_value", {}).get("q1"),
                "q3": current.get("daily_value", {}).get("q3"),
                "min": current.get("daily_value", {}).get("min"),
                "max": current.get("daily_value", {}).get("max"),
            },
            "reference": {
                "valid_days": reference.get("valid_days"),
                "coverage_ratio": reference.get("coverage_ratio"),
                "coverage_percent": _coverage_percent(reference.get("coverage_ratio")),
                "sample_count": reference.get("sample_count"),
                "mean": reference.get("daily_value", {}).get("mean"),
                "median": reference.get("daily_value", {}).get("median"),
                "q1": reference.get("daily_value", {}).get("q1"),
                "q3": reference.get("daily_value", {}).get("q3"),
                "min": reference.get("daily_value", {}).get("min"),
                "max": reference.get("daily_value", {}).get("max"),
            },
            "baseline": {
                "valid_day_count": baseline.get("valid_day_count"),
                "sample_count": baseline.get("sample_count"),
                "center_value": baseline.get("center_value"),
                "p25": baseline.get("p25"),
                "p75": baseline.get("p75"),
                "sufficient": baseline.get("sufficient"),
                "minimum_valid_days": baseline.get("minimum_valid_days"),
            },
            "trend": {
                "slope_per_day": trend.get("slope_per_day"),
                "moving_average_7_current": trend.get("moving_average_7_current"),
                "moving_average_7_reference": trend.get("moving_average_7_reference"),
                "consecutive_days_above_reference": trend.get("consecutive_days_above_reference"),
                "consecutive_days_below_reference": trend.get("consecutive_days_below_reference"),
                "sign_changes": trend.get("sign_changes"),
            },
            "statistic_definitions": STATISTIC_DEFINITIONS,
            "caveats": evidence.get("caveats", []),
        }

    def get_metric_summary(self, metric: str, window: str) -> dict:
        row = latest_metric_assessment(self.session, metric, window)
        if row is None:
            return {"found": False, "metric": metric, "window": window, "message": "No stored assessment for this metric/window."}
        return self._metric_common(row, metric, window)

    def compare_periods(self, metric: str, window: str) -> dict:
        row = latest_metric_assessment(self.session, metric, window)
        if row is None:
            return {"found": False, "metric": metric, "window": window, "message": "No stored assessment for this metric/window."}
        full = self._metric_common(row, metric, window)
        return {
            "found": True,
            "metric": metric,
            "label": full["label"],
            "unit": full["unit"],
            "window": window,
            "period_start": full["period_start"],
            "period_end": full["period_end"],
            "reference_period_start": full["reference_period_start"],
            "reference_period_end": full["reference_period_end"],
            "current_period_value": full["current_period_value"],
            "reference_period_value": full["reference_period_value"],
            "difference_current_minus_reference": full["difference_current_minus_reference"],
            "direction": full["direction"],
            "target_low": full["target_low"],
            "target_high": full["target_high"],
            "direction_change_z": full["direction_change_z"],
            "direction_change_z_threshold": full["thresholds"]["direction_change_z"],
            "trend_label": full["trend_label"],
            "data_sufficiency": full["data_sufficiency"],
            "data_sufficiency_reasons": full["data_sufficiency_reasons"],
            "current": {
                "valid_days": full["current"]["valid_days"],
                "coverage_ratio": full["current"]["coverage_ratio"],
                "coverage_percent": full["current"]["coverage_percent"],
            },
            "reference": {
                "valid_days": full["reference"]["valid_days"],
                "coverage_ratio": full["reference"]["coverage_ratio"],
                "coverage_percent": full["reference"]["coverage_percent"],
            },
            "statistic_definitions": STATISTIC_DEFINITIONS,
        }

    def get_health_assessment(self, dimension: str, window: str) -> dict:
        overall, dimensions, metrics = latest_snapshot(self.session, window)
        if overall is None:
            return {"found": False, "dimension": dimension, "window": window, "message": "No assessment snapshot stored."}
        if dimension == OVERALL_DIMENSION_CODE:
            evidence = overall.evidence_json
            return {
                "found": True,
                "dimension": "overall",
                "dimension_label": "综合状态",
                "window": window,
                "period_start": overall.period_start.isoformat(),
                "period_end": overall.period_end.isoformat(),
                "trend_label": overall.trend_label,
                "status": evidence.get("overall_status"),
                "status_label": evidence.get("overall_status_label"),
                "summary": evidence.get("summary"),
                "label_counts": evidence.get("label_counts", {}),
                "attention_metrics": evidence.get("attention_metrics", []),
                "insufficient_metrics": evidence.get("insufficient_metrics", []),
                "data_quality": evidence.get("data_quality", {}),
                "dimensions": evidence.get("dimensions", []),
                "top_changes": evidence.get("top_changes", []),
                "metric_results": [
                    {
                        "metric": row.metric,
                        "label": row.trend_label,
                        "data_sufficiency": row.data_sufficiency,
                        "deviation": row.deviation,
                        "current_period_value": row.current_period_value,
                        "reference_period_value": row.reference_period_value,
                        "unit": METRICS[row.metric].unit,
                    }
                    for row in metrics
                ],
                "caveats": evidence.get("caveats", []),
            }
        if dimension not in DIMENSION_BY_CODE:
            return {"found": False, "dimension": dimension, "window": window, "message": "Unknown dimension."}
        row, members = latest_dimension_assessment(self.session, dimension, window)
        if row is None:
            return {"found": False, "dimension": dimension, "window": window, "message": "No dimension assessment stored."}
        evidence = row.evidence_json
        return {
            "found": True,
            "dimension": dimension,
            "dimension_label": DIMENSION_BY_CODE[dimension].label,
            "window": window,
            "period_start": row.period_start.isoformat(),
            "period_end": row.period_end.isoformat(),
            "trend_label": row.trend_label,
            "status": evidence.get("status"),
            "status_label": evidence.get("status_label"),
            "data_sufficiency": row.data_sufficiency,
            "summary": evidence.get("summary"),
            "label_counts": evidence.get("label_counts", {}),
            "attention_metrics": evidence.get("attention_metrics", []),
            "insufficient_metrics": evidence.get("insufficient_metrics", []),
            "members": evidence.get("members", []),
            "caveats": evidence.get("caveats", []),
        }

    def get_data_coverage(self, metric: str, window: str) -> dict:
        series = get_series(self.session, metric, window)
        if series is None:
            return {"found": False, "metric": metric, "window": window, "message": "No daily data for this metric."}
        return {
            "found": True,
            "metric": metric,
            "window": window,
            "period_start": series.start_date.isoformat(),
            "period_end": series.end_date.isoformat(),
            "calendar_days": series.calendar_days,
            "valid_days": series.valid_days,
            "coverage_ratio": series.coverage_ratio,
            "coverage_percent": _coverage_percent(series.coverage_ratio),
            "sample_count": series.sample_count,
            "minimum_valid_days": series.minimum_valid_days,
            "sufficient": series.sufficient,
        }

    def get_v3_scoring(self, dimension: str = "overall") -> dict:
        overview = build_overview(self.session)
        if overview is None:
            return {"found": False, "message": "No V3.0 score snapshot is available; run analytics rebuild first."}
        evaluation = overview["evaluation"]

        def compact_evaluation(ev: dict) -> dict:
            return {
                "evaluation_date": str(ev.get("evaluation_date", "")),
                "period_start": str(ev.get("period_start", "")), "period_end": str(ev.get("period_end", "")),
                "algorithm_version": ev.get("algorithm_version"), "rule_version": ev.get("rule_version"),
                "overall_score": ev.get("overall_score"), "overall_rating": ev.get("overall_rating"),
                "overall_status": ev.get("overall_status"), "valid_dimension_count": ev.get("valid_dimension_count"),
                "valid_dimension_weight": ev.get("valid_dimension_weight"),
                "data_coverage": ev.get("data_coverage"), "headline_base": ev.get("headline_base", ""),
                "missing_dimensions": ev.get("missing_dimensions", []), "caveats": ev.get("caveats", []),
            }

        dimensions = [
            {key: d.get(key) for key in ("dimension_key", "label", "short_label", "score", "rating", "status", "weight",
                                         "factor_weight_coverage", "data_coverage", "valid_factor_count",
                                         "missing_factor_count", "summary")}
            for d in overview["dimensions"]
        ]
        base = {"found": True, "evaluation": compact_evaluation(evaluation), "dimensions": dimensions}
        if dimension == "overall":
            return base
        detail = build_dimension(self.session, dimension)
        if detail is None:
            return {"found": False, "message": "Unknown V3.0 dimension."}
        factors = []
        for f in detail["factors"]:
            explanation = f.get("explanation") or {}
            factors.append({
                "factor_key": f.get("factor_key"), "factor_name": f.get("factor_name"),
                "weight": f.get("weight"), "unit": f.get("unit"), "method": f.get("method"),
                "direction": f.get("direction"), "score": f.get("score"), "rating": f.get("rating"),
                "current_value": f.get("current_value"), "baseline": f.get("baseline"),
                "anchors": f.get("anchors"), "coverage": f.get("coverage"), "comparison": f.get("comparison"),
                "included_in_dimension": f.get("included_in_dimension"), "exclusion_reason": f.get("exclusion_reason"),
                "explanation": explanation.get("summary", ""),
            })
        base["dimension"] = next((d for d in dimensions if d.get("dimension_key") == dimension), None)
        base["factors"] = factors
        return base

    def get_recent_insights(self, limit: int) -> dict:
        rows = list(
            self.session.scalars(
                select(HealthInsight)
                .where(HealthInsight.status == "success")
                .order_by(HealthInsight.id.desc())
                .limit(limit)
            )
        )
        return {
            "found": True,
            "insights": [
                {
                    "id": row.id,
                    "insight_type": row.insight_type,
                    "metric": row.metric,
                    "period_start": row.period_start.isoformat() if row.period_start else None,
                    "period_end": row.period_end.isoformat() if row.period_end else None,
                    "model_id": row.model_id,
                    "prompt_version": row.prompt_version,
                    "generated_at": row.generated_at.isoformat() if row.generated_at else None,
                    "text": (row.text or "")[:500],
                }
                for row in rows
            ],
        }


def assert_safe_payload(payload: Any) -> None:
    """Safety guard for AI-visible evidence: reject forbidden keys recursively."""

    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in SENSITIVE_KEYS:
                raise ToolError("sensitive_data_blocked", "Tool result contains a forbidden raw/sensitive field.")
            assert_safe_payload(value)
    elif isinstance(payload, list):
        for item in payload:
            assert_safe_payload(item)
