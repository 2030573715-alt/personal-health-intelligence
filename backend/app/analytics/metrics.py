"""Phase 4 metric registry: units, stats, source priority, limits and versions."""

from __future__ import annotations

from dataclasses import dataclass, field

# Source groups used for the *per-day* primary source selection.  The two Apple
# Watch models are intentionally one group (5/11 must not become two metrics).
WATCH = 2
PHONE = 1
OTHER = 0

DAILY_ALGORITHM_VERSION = "daily-v1"
BASELINE_ALGORITHM_VERSION = "baseline-median-iqr-v1"

WINDOW_DAYS: dict[str, int | None] = {"7": 7, "30": 30, "90": 90, "365": 365, "all": None}
MIN_VALID_DAYS: dict[str, int] = {"7": 4, "30": 15, "90": 45, "365": 180, "all": 30}
BASELINE_WINDOWS: tuple[str, ...] = ("30", "90", "365", "all")


@dataclass(frozen=True, slots=True)
class MetricDefinition:
    key: str
    label: str
    unit: str
    value_field: str  # value_mean or value_sum
    aggregation: str
    description: str
    plausible_min: float
    plausible_max: float
    source_preference: tuple[int, ...] = (WATCH, PHONE, OTHER)
    is_core: bool = False
    # Extra minimum valid days for sparse metrics (applied on top of
    # MIN_VALID_DAYS[window]).  Zero means only the window threshold applies.
    min_valid_days: int = 0


# The first 12 entries are the required first-batch core metrics from the V2.0
# task book.  Secondary metrics are built from data already present in the
# standardized tables; no new raw collection is required.
_METRIC_LIST: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        key="heart_rate", label="心率", unit="count/min", value_field="value_mean",
        aggregation="daily_mean", description="按日计算心率均值/中位数/最小/最大；Watch 优先，缺失日不补零。",
        plausible_min=20, plausible_max=250, is_core=True,
    ),
    MetricDefinition(
        key="resting_heart_rate", label="静息心率", unit="count/min", value_field="value_mean",
        aggregation="daily_mean", description="每日静息心率均值；Watch 优先，其余来源仅作 fallback。",
        plausible_min=20, plausible_max=200, is_core=True,
    ),
    MetricDefinition(
        key="hrv_sdnn", label="HRV (SDNN)", unit="ms", value_field="value_mean",
        aggregation="daily_mean", description="仅 HKQuantityTypeIdentifierHeartRateVariabilitySDNN；不混用其他 HRV 定义。",
        plausible_min=1, plausible_max=500, is_core=True,
    ),
    MetricDefinition(
        key="sleep_total", label="睡眠总时长", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="按醒来日期归属；Asleep Core/Deep/REM/Unspecified 之和，不含 Awake/InBed。",
        plausible_min=0, plausible_max=1440, is_core=True,
    ),
    MetricDefinition(
        key="steps", label="步数", unit="count", value_field="value_sum",
        aggregation="daily_sum", description="区间按分钟摊分后按来源优先级合并；不是多来源原始值直接相加。",
        plausible_min=0, plausible_max=200000, is_core=True,
    ),
    MetricDefinition(
        key="active_energy", label="活动能量", unit="kcal", value_field="value_sum",
        aggregation="daily_sum", description="ActivitySummary 优先，无 summary 的日期按来源优先级聚合原始记录。",
        plausible_min=0, plausible_max=5000, is_core=True,
        source_preference=(WATCH, PHONE, OTHER),
    ),
    MetricDefinition(
        key="exercise_time", label="锻炼时间", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="ActivitySummary appleExerciseTime 优先，缺失摘要时用原始记录 fallback。",
        plausible_min=0, plausible_max=1440, is_core=True,
        source_preference=(WATCH, PHONE, OTHER),
    ),
    MetricDefinition(
        key="workout_count", label="运动次数", unit="count", value_field="value_sum",
        aggregation="daily_sum", description="Workout 按本地开始日期归属的每日次数。",
        plausible_min=0, plausible_max=100, is_core=True,
    ),
    MetricDefinition(
        key="workout_duration", label="运动时长", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="Workout duration 的每日合计，按本地开始日期归属。",
        plausible_min=0, plausible_max=1440, is_core=True,
    ),
    MetricDefinition(
        key="workout_distance", label="运动距离", unit="km", value_field="value_sum",
        aggregation="daily_sum", description="Workout distance 的每日合计；距离为空的运动不计入距离分子。",
        plausible_min=0, plausible_max=500, is_core=True,
    ),
    MetricDefinition(
        key="vo2max", label="最大摄氧量 (VO₂ Max)", unit="mL/min·kg", value_field="value_mean",
        aggregation="daily_mean", description="稀疏指标；仅显示/基线计算，不做单日推断。",
        plausible_min=5, plausible_max=90, is_core=True, min_valid_days=20,
    ),
    MetricDefinition(
        key="oxygen_saturation", label="血氧", unit="%", value_field="value_mean",
        aggregation="daily_mean", description="原始 0–1 小数换算为百分比；稀疏指标，最低有效天数高于普通窗口阈值。",
        plausible_min=50, plausible_max=100, is_core=True,
        source_preference=(WATCH, OTHER, PHONE), min_valid_days=20,
    ),
    MetricDefinition(
        key="sleep_core", label="核心睡眠", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="AsleepCore 分钟数，醒来日期归属。",
        plausible_min=0, plausible_max=1440,
    ),
    MetricDefinition(
        key="sleep_deep", label="深睡", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="AsleepDeep 分钟数，醒来日期归属。",
        plausible_min=0, plausible_max=1440,
    ),
    MetricDefinition(
        key="sleep_rem", label="REM 睡眠", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="AsleepREM 分钟数，醒来日期归属。",
        plausible_min=0, plausible_max=1440,
    ),
    MetricDefinition(
        key="sleep_awake", label="睡眠中清醒", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="Awake 分钟数；不计入睡眠总时长。",
        plausible_min=0, plausible_max=1440,
    ),
    MetricDefinition(
        key="sleep_inbed", label="卧床时间", unit="min", value_field="value_sum",
        aggregation="daily_sum", description="InBed 分钟数；不计入睡眠总时长。",
        plausible_min=0, plausible_max=1440,
    ),
    MetricDefinition(
        key="stand_hours", label="站立小时", unit="h", value_field="value_sum",
        aggregation="daily_sum", description="ActivitySummary standHours；Phase 4 暂不使用原始 stood-hour fallback。",
        plausible_min=0, plausible_max=24, is_core=False,
    ),
    MetricDefinition(
        key="respiratory_rate", label="呼吸频率", unit="count/min", value_field="value_mean",
        aggregation="daily_mean", description="睡眠/静息时呼吸频率日均值。",
        plausible_min=4, plausible_max=60,
    ),
    MetricDefinition(
        key="walking_speed", label="步行速度", unit="km/h", value_field="value_mean",
        aggregation="daily_mean", description="iPhone 优先；日均步行速度。",
        plausible_min=0, plausible_max=10, source_preference=(PHONE, WATCH, OTHER),
    ),
    MetricDefinition(
        key="environmental_audio", label="环境音量", unit="dBASPL", value_field="value_mean",
        aggregation="daily_mean", description="环境音频暴露日均值；Watch 为主。",
        plausible_min=20, plausible_max=140,
    ),
    MetricDefinition(
        key="headphone_audio", label="耳机音量", unit="dBASPL", value_field="value_mean",
        aggregation="daily_mean", description="耳机音频暴露日均值；iPhone 优先。",
        plausible_min=0, plausible_max=140, source_preference=(PHONE, WATCH, OTHER),
    ),
    MetricDefinition(
        key="wrist_temperature", label="睡眠腕温", unit="°C", value_field="value_mean",
        aggregation="daily_mean", description="睡眠腕温日均值；稀疏指标。",
        plausible_min=30, plausible_max=43, min_valid_days=20,
    ),
    MetricDefinition(
        key="sleeping_breathing_disturbances", label="睡眠呼吸紊乱", unit="count", value_field="value_mean",
        aggregation="daily_mean", description="睡眠呼吸紊乱指数日均值；稀疏指标，不形成诊断。",
        plausible_min=0, plausible_max=100, min_valid_days=20,
    ),
)

METRICS: dict[str, MetricDefinition] = {item.key: item for item in _METRIC_LIST}
CORE_METRICS: tuple[str, ...] = tuple(item.key for item in _METRIC_LIST if item.is_core)


def get_metric(key: str) -> MetricDefinition | None:
    return METRICS.get(key)


def required_valid_days(key: str, window: str) -> int:
    """Minimum valid days for a metric/window (sparse floor included)."""

    definition = METRICS[key]
    return max(MIN_VALID_DAYS[window], definition.min_valid_days)


def is_plausible(definition: MetricDefinition, value: float) -> bool:
    return definition.plausible_min <= value <= definition.plausible_max
