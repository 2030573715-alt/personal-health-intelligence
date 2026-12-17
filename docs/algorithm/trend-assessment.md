# 趋势评估与综合状态口径（Phase 5，`trend-v1`）

- 实现：`backend/app/analytics/assessments.py`、`assessment_rules.py`
- 规则版本：`trend-v1`
- 结果表：`health_assessments`（96 metric rows + 20 dimension rows + 4 overall rows = 120）
- 不产生 0–100 健康分；不调用 AI；不宣称因果；不作医疗判断。
- 所有评估包含 `evidence_json`，其中记录当前/参考/基线窗口、有效天、样本数、日值、统计量、阈值和规则版本。

## 1. 窗口

对当前最新 daily 日期（实际为 2026-12-16），支持 4 个窗口：

| window | 当前周期 | 参考周期 | 基线 |
|---|---|---|---|
| 7 | 最近 7 天 | 紧邻其前的 7 天 | 当前周期开始前的全部个人历史 |
| 30 | 最近 30 天 | 紧邻其前的 30 天 | 同上 |
| 90 | 最近 90 天 | 紧邻其前的 90 天 | 同上 |
| 365 | 最近 365 天 | 紧邻其前的 365 天 | 同上 |

- 当前周期 = `[end - window + 1, end]`；参考周期 = 与当前等长、结束于当前周期前一天。
- 基线是 `compute_baseline(..., window="all", end_date=当前周期前一天)`，即所有早于当前周期的个人历史；不把当前周期放进基线。
- 基线沿用 Phase 4 的有效性过滤、最低有效天、中位数/P25/P75；不使用人群均值。
- Phase 4 已存基线快照的结束日期是最新 daily 日期；Phase 5 为避免当前周期污染，按上述规则重新计算“当前窗口之前”的基线，并在指标证据中记录。
- current/reference 的 `value_field`：点指标 `value_mean`，总量指标 `value_sum`；过滤 null、`sample_count<=0` 和合理性范围外值。

## 2. 数据充分性

- 当前周期和参考周期分别要求 `required_valid_days(metric, window)`（Phase 4 的阈值，稀疏指标额外下限 20）。
- 当前周期之前的历史必须能产生 `sufficient=true` 的基线（all 窗口阈值 30 有效天；稀疏指标额外 20）。
- 任一不满足 → `trend_label="insufficient_data"`，`data_sufficiency="insufficient"`；证据列出原因，如 `current_valid_days<20`。
- 数据不足时仍返回当前/参考可用统计量，但不形成方向标签。
- 实际数据里 VO₂ Max 的 7/30/90/365d 均 insufficient；血氧 7/90/365d insufficient；具体分布见 `reports/phase-05/quality_report.md`。

## 3. 方向规则（所有 24 指标）

方向是统计解释规则，不是医疗建议。`higher_is_better` / `lower_is_better` 只在该指标个人基线内使用；超过基线范围先进入 `out_of_baseline`。

| metric | 维度 | 方向 | 目标范围 | min_scale | 核心 |
|---|---|---|---|---:|---|
| `heart_rate` | 心脏与心率 | `lower_is_better` | — | 1 | 是 |
| `resting_heart_rate` | 心脏与心率 | `lower_is_better` | — | 1 | 是 |
| `hrv_sdnn` | 心脏与心率 | `higher_is_better` | — | 1 | 是 |
| `sleep_total` | 睡眠与恢复 | `toward_target` | 420–540 min | 10 | 是 |
| `steps` | 日常活动 | `higher_is_better` | — | 100 | 是 |
| `active_energy` | 日常活动 | `higher_is_better` | — | 10 | 是 |
| `exercise_time` | 运动与体能 | `higher_is_better` | — | 5 | 是 |
| `workout_count` | 运动与体能 | `higher_is_better` | — | 0.25 | 是 |
| `workout_duration` | 运动与体能 | `higher_is_better` | — | 5 | 是 |
| `workout_distance` | 运动与体能 | `higher_is_better` | — | 0.25 | 是 |
| `vo2max` | 运动与体能 | `higher_is_better` | — | 0.5 | 是 |
| `oxygen_saturation` | 身体状态与活力 | `toward_target` | 95–100% | 0.25 | 是 |
| `sleep_core` | 睡眠与恢复 | `context_dependent` | — | 5 | 否 |
| `sleep_deep` | 睡眠与恢复 | `context_dependent` | — | 5 | 否 |
| `sleep_rem` | 睡眠与恢复 | `context_dependent` | — | 5 | 否 |
| `sleep_awake` | 睡眠与恢复 | `lower_is_better` | — | 5 | 否 |
| `sleep_inbed` | 睡眠与恢复 | `context_dependent` | — | 5 | 否 |
| `stand_hours` | 日常活动 | `higher_is_better` | — | 0.5 | 否 |
| `respiratory_rate` | 身体状态与活力 | `context_dependent` | — | 0.5 | 否 |
| `walking_speed` | 日常活动 | `higher_is_better` | — | 0.1 | 否 |
| `environmental_audio` | 身体状态与活力 | `lower_is_better` | — | 1 | 否 |
| `headphone_audio` | 身体状态与活力 | `lower_is_better` | — | 1 | 否 |
| `wrist_temperature` | 身体状态与活力 | `context_dependent` | — | 0.1 | 否 |
| `sleeping_breathing_disturbances` | 身体状态与活力 | `lower_is_better` | — | 0.25 | 否 |

- 12 个核心指标全部有明确方向：静息心率/心率低为有利、步数等高为有利、睡眠与血氧按目标范围、VO₂ Max 高为有利。
- HRV 使用个人基线：`higher_is_better` 只在个人基线范围内解释；若显著高于基线（|robust z| ≥ 2.5）优先标为 `out_of_baseline`，不会直接标 `improving`。基线外的低值也同样先归 `out_of_baseline`。
- `toward_target` 只比较离目标范围的距离是否缩短/拉大，不把“越高”一概当改善。
- `context_dependent` 不输出单纯“越高/越低更好”的结论，只做基线偏离和波动标签；不影响核心指标的规定方向。

## 4. 稳健偏离与方向分数

- `iqr = baseline.p75 - baseline.p25`
- `robust_scale = max(iqr / 1.349, rule.min_scale)`；`min_scale` 是避免 IQR=0 时除零的数值下限，不是医疗阈值。
- `deviation = (current_median - baseline_center) / robust_scale`（`trend-v1` 的“稳健 z”）
- `direction_change_z`：
  - higher：`(current_median - reference_median) / robust_scale`
  - lower：`-(current_median - reference_median) / robust_scale`
  - target：`(dist(reference, target) - dist(current, target)) / robust_scale`
  - context_dependent：无方向值。
- 方向阈值 `DIRECTION_CHANGE_Z = 0.5`。

## 5. 标签优先级

1. 数据不充分 → `insufficient_data`
2. `abs(deviation) >= 2.5` → `out_of_baseline`
3. 波动条件成立 → `fluctuating`
4. `direction_change_z >= +0.5` → `improving`
5. `direction_change_z <= -0.5` → `declining`
6. 其他 → `stable`

- `out_of_baseline` 优先于方向标签，且是双向的：显著高于个人基线也可能只是需要观察，不等于“更健康”。
- `context_dependent` 指标不能进入 improving/declining；只有 stable/fluctuating/out_of_baseline/insufficient_data。
- 当前周期使用中位数（对单日异常稳健）；单日极端值不会把 7 天中位数直接推成 out_of_baseline。测试 `test_single_day_outlier_does_not_trigger_persistent_out_or_fluctuating` 通过。

### 5.1 fluctuating

- 当前日值相对基线的 z：`z >= 1.0` 计 high day，`z <= -1.0` 计 low day；不能只看样本条数。
- 两边都“像样”：high_days ≥ 2、low_days ≥ 2，且 `min(high,low)/max(high,low) >= 0.5`。
- 同时，当前中位数相对参考中位数（`net_z`）的绝对变化 < 1.0，或当前 Theil–Sen 斜率与该变化方向冲突并达到幅度阈值（|slope_over_window_z| ≥ 0.75、|net_z| ≥ 0.5）。
- 只有 `both_sides && |net_z|<1.0` 或 `opposite_slope` 才标 `fluctuating`。
- 不能只是因为“某一天特别高”就标 fluctuating；必须满足日数/平衡条件。

### 5.2 另外计算并写入证据的持续/趋势量

- Theil–Sen 斜率（按日历日；中位数两两斜率），及其相对窗口缩放 `slope_over_window_z`。
- 当前/参考窗口末尾最多 7 个有效值的移动平均 `moving_average_7_*`。
- 截至窗口末、连续高于/低于参考中位数的有效日数 `consecutive_days_above_reference` / `below`。
- 当前窗口的 sign changes 次数。
- 这些字段用于审计；标签规则明确依赖 slope 的波动分支和当前/参考中位数。

## 6. 五个维度

| code | 显示名 | 指标 |
|---|---|---|
| `heart` | 心脏与心率 | heart_rate、resting_heart_rate、hrv_sdnn |
| `sleep` | 睡眠与恢复 | sleep_total、sleep_core、sleep_deep、sleep_rem、sleep_awake、sleep_inbed |
| `fitness` | 运动与体能 | vo2max、workout_count、workout_duration、workout_distance、exercise_time |
| `activity` | 日常活动 | steps、active_energy、stand_hours、walking_speed |
| `vitality` | 身体状态与活力 | oxygen_saturation、respiratory_rate、wrist_temperature、sleeping_breathing_disturbances、environmental_audio、headphone_audio |

- 维度 `trend_label` 取成员的 worst-important 优先级：
  `out_of_baseline > declining > fluctuating > insufficient_data > improving > stable`。
- 因此单项异常不会被稳定成员掩盖；任何不足也不会被写成稳定；每个成员标签和 `insufficient_metrics` 都存入维度证据。
- `data_sufficiency`：全部成员 sufficient → `sufficient`；全不足 → `insufficient`；其余 → `partial`。
- 不把不同单位的指标相加，不生成 0–100 健康分。
- 维度没有 current/reference 标量合并值（`current_period_value`/`reference_period_value` 为 null）；`deviation` 为成员 |deviation| 最大值，仅作审计量。

## 7. 综合状态

- 整体 `overall` 行类似维度聚合，但成员是 24 个 metric rows。
- `overall_status`（`evidence_json`/API）：`stable`（稳定）/ `attention`（值得关注）/ `insufficient_data`（数据不足）。
  - `attention`：至少一个成员属于 `out_of_baseline`、`declining` 或 `fluctuating`；
  - 否则至少一个 `insufficient_data` 时 → `insufficient_data`；
  - 其他 → `stable`（improving/stable 均列入稳定）。
- 生成：
  - `summary` 文本（中文、基于标签计数与人数，不包含诊断性断言）；
  - `top_changes` 最多 3 条，按严重度和 |deviation| 排序（可能包括 improving）；
  - `data_quality`：充分/不足/attention 指标数；
  - 五个 `dimensions` 的状态和标签。
- 不生成类似“医学权威分数”的 0–100 分数。
- 没有因果/相关性推断；`CAVEATS` 固定写明“统计趋势，不构成医疗建议；不推断因果”。
- 医疗诊断措辞测试逐条扫描全部生成证据，禁止词含“确诊/诊断为/患有/疾病/病因/治疗/治愈/处方/用药”。

## 8. API / CLI

```bash
cd backend
# 只重建评估
.venv/bin/python -m app.analytics.cli assess
# 同时重建 daily_metrics + health_baselines + assessments
.venv/bin/python -m app.analytics.cli rebuild
```

- `GET /api/v1/metrics/{metric}/trend?window=7|30|90|365` → 单指标完整 assessment + evidence。
- `GET /api/v1/assessments/overview?window=...` → overall 状态、五维状态、top_changes、metric_results、data_quality、caveats。
- `GET /api/v1/assessments/{dimension}?window=...` → heart/sleep/fitness/activity/vitality/overall 详情与成员证据。
- `GET /api/v1/metrics` 也返回每个指标的 direction/target_low/target_high。
- `/trend`、`/overview` 只接受 7/30/90/365；`all` 是 Phase 4 series 的窗口，不作为当前/参考趋势窗口。

## 9. 实际结果与限制

- 实际 `health_assessments`：120 行；96 metric + 20 dimension + 4 overall；`rule_version=trend-v1`。
- 实际 96 metric labels：improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient_data 29（四个窗口合计）。
- 当前数据没有超过 |z|≥2.5 的指标（4 个窗口）；`out_of_baseline` 机制由边界测试覆盖。
- 实际每个窗口 overall 都是 `attention`（7d declining、30d fluctuating、90d declining、365d fluctuating）；所有维度/成员标签和不足列表在 `reports/phase-05/quality_report.md`。
- 不实现 Phase 6 AI 洞察；`health_insights` 仍为 0。
