# 个人基线口径（Phase 4，`baseline-median-iqr-v1`）

- 实现：`backend/app/analytics/baselines.py`
- 表：`health_baselines`
- 不采用人群均值/人群百分位；仅用个人历史每日值。
- 不使用 AI；不做诊断。

## 1. 算法

对某指标、某窗口（30/90/365/all）：
1. 取窗口内 `daily_metrics` 行的目标值（点指标 `value_mean`，总量指标 `value_sum`）；
2. 排除 null、`sample_count<=0`、超出 `docs/algorithm/daily-metrics.md` 合理性范围的每日值；
3. 用剩余每日值计算：
   - `center_value` = 中位数（P50）
   - `dispersion_low` = P25
   - `dispersion_high` = P75
4. 记录 `window_start/window_end/window_days`、`valid_day_count`、`sample_count`（被采用日的 sample_count 之和）、`unit`、`algorithm_version`、`computed_at`。

说明：
- 每日值等权：一个日期只贡献一个数据点，**不会因为当天心跳采样更多而给该日更高权重**；`sample_count` 仅用于覆盖/透明度。
- P25/P50/P75 采用线性插值（纯 Python 实现，不依赖 NumPy）。
- `all` 窗口的开始日期是该指标最早 daily 日期，结束日期为最新日期。
- 首次重建为快照：窗口结束于最新 daily 日期。Phase 5 计算“当前周期 vs 参考期”时，可用 `compute_baseline(..., end_date=参考期最后一天)` 避免把当前周期本身收入基线。
- 每次重建仅删除/替换当前版本（`baseline-median-iqr-v1`）的基线行；其他 algorithm version 可保留用于版本追溯。

## 2. 窗口与最低有效天

| 窗口 | 最低有效天 |
|---|---:|
| 30d | 15 |
| 90d | 45 |
| 365d | 180 |
| all | 30 |

- 稀疏指标 VO₂Max、血氧、睡眠腕温、睡眠呼吸紊乱额外最低有效天 **20**；实际要求为 `max(窗口阈值, 20)`。
- `valid_day_count < 最低有效天` 时：
  - 仍保存基线行、`sample_count`、`valid_day_count`、`window_*`；
  - `center_value`、`dispersion_low`、`dispersion_high` 为 null；
  - API `sufficient=false`，调用方必须按 insufficient_data 处理，不能把 null 当 0 或当作正常范围。
- 实际数据中 96 条基线快照：80 条 sufficient，16 条 insufficient（见 `reports/phase-04/quality_report.md`）。

## 3. 有效性范围

仅排除明显不合理的每日值（范围不是医学标准，也不用于诊断）：

- heart_rate 20–250 bpm；resting_heart_rate 20–200 bpm；hrv_sdnn 1–500 ms；
- sleep_total/阶段 0–1440 min；steps 0–200000；active_energy 0–5000 kcal；exercise_time 0–1440 min；stand_hours 0–24 h；
- workout_count 0–100；workout_duration 0–1440 min；workout_distance 0–500 km；
- vo2max 5–90；oxygen_saturation 50–100%；respiratory_rate 4–60；walking_speed 0–10 km/h；
- environmental/headphone_audio 0–140 dBASPL；wrist_temperature 30–43°C；sleeping_breathing_disturbances 0–100。

- 被排除的 daily 行不参与中位数/P25/P75，也不计入 `valid_day_count`/`sample_count`。
- 原始 daily_metrics 保留原值，便于审计；过滤发生在基线计算层。
- 本阶段实际数据的所有 daily 值均在合理性范围内（quality report 的 `implausible daily values = {}`）。

## 4. 版本

- `algorithm_version = "baseline-median-iqr-v1"`。
- `health_baselines.algorithm_version` 随结果写入；窗口唯一键包含 metric/window_start/window_end/algorithm_version。
- 重建命令：`cd backend && .venv/bin/python -m app.analytics.cli rebuild`。
- 修改算法/阈值时必须提高版本号，并保留旧版本结果或明确迁移说明；不能静默改变既有版本的含义。

## 5. 已知限制

- 当前 Phase 4 只生成 snapshot baselines（窗口结束于最新数据日期），不生成趋势标签、不做“当前 vs 参考期”结论（Phase 5）。
- 稀疏指标即使有 `/all` 基线，也应在 Phase 5 结合 valid days、coverage、sample_count 判断置信程度；本阶段已用 `sufficient=false` 和最小有效天进行第一层限制。
- 运动类指标只在有 workout 的日期存在；没有 workout 记录的日期不会被填为 0，因此 workout_count 的基线基于有运动的天数，不是“所有日子运动概率”的基线。
