"""Phase 5 trend direction rules, dimensions and thresholds.

Direction is a *trend interpretation* rule, not a diagnosis or treatment
recommendation.  A direction always operates inside the personal baseline gate:
a large deviation in either direction becomes out_of_baseline rather than
being called improving/declining.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.analytics.metrics import METRICS

TREND_RULE_VERSION = "trend-v1"
TREND_WINDOWS: tuple[str, ...] = ("7", "30", "90", "365")

HIGHER_IS_BETTER = "higher_is_better"
LOWER_IS_BETTER = "lower_is_better"
TOWARD_TARGET = "toward_target"
CONTEXT_DEPENDENT = "context_dependent"
VALID_DIRECTIONS = (HIGHER_IS_BETTER, LOWER_IS_BETTER, TOWARD_TARGET, CONTEXT_DEPENDENT)

ATTENTION_LABELS = frozenset({"out_of_baseline", "declining", "fluctuating"})
LABEL_SEVERITY = {
    "out_of_baseline": 4,
    "declining": 3,
    "fluctuating": 2,
    "improving": 1,
    "insufficient_data": 0,
    "stable": -1,
}
# Labels considered worse (in this order) when a dimension is summarized.
DIMENSION_LABEL_PRIORITY = (
    "out_of_baseline",
    "declining",
    "fluctuating",
    "insufficient_data",
    "improving",
    "stable",
)

# Thresholds are rule-versioned and documented in docs/algorithm/trend-rules.md.
OUT_OF_BASELINE_ABS_Z = 2.5
DIRECTION_CHANGE_Z = 0.5
FLUCTUATION_HIGH_Z = 1.0
FLUCTUATION_MIN_SIDE_DAYS = 2
FLUCTUATION_BALANCE_RATIO = 0.5
FLUCTUATION_NET_Z_LIMIT = 1.0
SLOPE_CONTRAST_Z = 0.75


@dataclass(frozen=True, slots=True)
class AssessmentRule:
    metric: str
    direction: str
    min_scale: float
    target_low: float | None = None
    target_high: float | None = None
    note: str = ""


@dataclass(frozen=True, slots=True)
class DimensionDefinition:
    code: str
    label: str
    metrics: tuple[str, ...]


# All 24 metrics get an explicit interpretation rule.  Core metrics are
# covered as required by the task book; the secondary metrics make the five
# dimensions more informative without inventing new measurements.
_RULES: tuple[AssessmentRule, ...] = (
    AssessmentRule("heart_rate", LOWER_IS_BETTER, 1.0, note="Daily average; activity context matters."),
    AssessmentRule("resting_heart_rate", LOWER_IS_BETTER, 1.0),
    AssessmentRule(
        "hrv_sdnn", HIGHER_IS_BETTER, 1.0,
        note="Higher is only favorable inside the personal baseline; above-baseline is out_of_baseline.",
    ),
    AssessmentRule(
        "sleep_total", TOWARD_TARGET, 10.0, target_low=420, target_high=540,
        note="420–540 min target is a reference range, not a medical prescription.",
    ),
    AssessmentRule("steps", HIGHER_IS_BETTER, 100.0),
    AssessmentRule("active_energy", HIGHER_IS_BETTER, 10.0),
    AssessmentRule("exercise_time", HIGHER_IS_BETTER, 5.0),
    AssessmentRule("workout_count", HIGHER_IS_BETTER, 0.25),
    AssessmentRule("workout_duration", HIGHER_IS_BETTER, 5.0),
    AssessmentRule("workout_distance", HIGHER_IS_BETTER, 0.25),
    AssessmentRule("vo2max", HIGHER_IS_BETTER, 0.5),
    AssessmentRule(
        "oxygen_saturation", TOWARD_TARGET, 0.25, target_low=95, target_high=100,
        note="Target range is a display reference; not a diagnosis.",
    ),
    AssessmentRule("sleep_core", CONTEXT_DEPENDENT, 5.0),
    AssessmentRule("sleep_deep", CONTEXT_DEPENDENT, 5.0),
    AssessmentRule("sleep_rem", CONTEXT_DEPENDENT, 5.0),
    AssessmentRule("sleep_awake", LOWER_IS_BETTER, 5.0),
    AssessmentRule("sleep_inbed", CONTEXT_DEPENDENT, 5.0),
    AssessmentRule("stand_hours", HIGHER_IS_BETTER, 0.5),
    AssessmentRule("respiratory_rate", CONTEXT_DEPENDENT, 0.5),
    AssessmentRule("walking_speed", HIGHER_IS_BETTER, 0.1),
    AssessmentRule("environmental_audio", LOWER_IS_BETTER, 1.0),
    AssessmentRule("headphone_audio", LOWER_IS_BETTER, 1.0),
    AssessmentRule("wrist_temperature", CONTEXT_DEPENDENT, 0.1),
    AssessmentRule("sleeping_breathing_disturbances", LOWER_IS_BETTER, 0.25),
)
ASSESSMENT_RULES: dict[str, AssessmentRule] = {rule.metric: rule for rule in _RULES}

DIMENSION_DEFS: tuple[DimensionDefinition, ...] = (
    DimensionDefinition("heart", "心脏与心率", ("heart_rate", "resting_heart_rate", "hrv_sdnn")),
    DimensionDefinition(
        "sleep", "睡眠与恢复",
        ("sleep_total", "sleep_core", "sleep_deep", "sleep_rem", "sleep_awake", "sleep_inbed"),
    ),
    DimensionDefinition(
        "fitness", "运动与体能",
        ("vo2max", "workout_count", "workout_duration", "workout_distance", "exercise_time"),
    ),
    DimensionDefinition("activity", "日常活动", ("steps", "active_energy", "stand_hours", "walking_speed")),
    DimensionDefinition(
        "vitality", "身体状态与活力",
        ("oxygen_saturation", "respiratory_rate", "wrist_temperature",
         "sleeping_breathing_disturbances", "environmental_audio", "headphone_audio"),
    ),
)
DIMENSION_BY_CODE: dict[str, DimensionDefinition] = {item.code: item for item in DIMENSION_DEFS}
DIMENSION_BY_METRIC: dict[str, DimensionDefinition] = {
    metric: dimension for dimension in DIMENSION_DEFS for metric in dimension.metrics
}
OVERALL_DIMENSION_CODE = "overall"
OVERALL_DIMENSION_LABEL = "综合状态"

# Fail fast if the registry and rule/dimension tables drift apart.
assert set(ASSESSMENT_RULES) == set(METRICS)
assert set(DIMENSION_BY_METRIC) == set(METRICS)
for _rule in ASSESSMENT_RULES.values():
    assert _rule.direction in VALID_DIRECTIONS
    if _rule.direction == TOWARD_TARGET:
        assert _rule.target_low is not None and _rule.target_high is not None
        assert _rule.target_low <= _rule.target_high


def is_core(key: str) -> bool:
    return METRICS[key].is_core
