# Phase 5 实施计划：趋势分析与健康评估引擎

- 依据：`docs/V2.0《个人健康系统初步构建》.md` Phase 5（第 624 行起）
- 起始提交：`bd3fe8f`（Phase 4）
- 范围：仅 Phase 5；不接入 AI/LLM（Phase 6），不实现前端（Phase 7）。
- 前置数据：Phase 4 的 14,896 条 daily_metrics、96 条 health_baselines。

## 1. 核心对象

- 输入：`daily_metrics`（按 `metric` 的 `value_field`，经 Phase 4 的合理性范围过滤）。
- 当前周期：7/30/90/365 天，结束于最新 daily 日期（可传入 end_date）。
- 参考周期：与当前周期等长的、紧邻其前面的周期。
- 个人基线：当前周期之前的所有历史 daily 值，用 Phase 4 同一 `compute_baseline` 中位数/P25/P75 算法重新计算（不包含当前周期，避免把当前放进基线）。
- 输出：`health_assessments`（metric 级、dimension 级、overall 级），规则版本 `trend-v1`。

## 2. 指标方向

- `lower_is_better`：heart_rate、resting_heart_rate、sleep_awake、environmental_audio、headphone_audio、sleeping_breathing_disturbances。
- `higher_is_better`：hrv_sdnn（仅在个人基线内作方向解释；超出基线为 out_of_baseline）、steps、active_energy、exercise_time、workout_count、workout_duration、workout_distance、vo2max、stand_hours、walking_speed。
- `toward_target`：sleep_total（420–540 min 参考范围）、oxygen_saturation（95–100% 参考范围）。
- `context_dependent`：sleep_core、sleep_deep、sleep_rem、sleep_inbed、respiratory_rate、wrist_temperature（只根据基线偏离/波动判断，不把高/低单列为健康方向）。
- 全 24 个指标有显式规则；12 个核心指标全部有方向。

## 3. 统计与标签（trend-v1）

- 每个当前周期/参考周期计算有效天、覆盖、日均值/中位数/Q1/Q3/min/max、sample_count。
- 稳健尺度：`max((baseline P75-P25)/1.349, metric.min_scale)`。
- `deviation = (current_median - baseline_median) / robust_scale`。
- `direction_change_z`：
  - higher: `(current_median - reference_median)/scale`
  - lower: `-(current_median - reference_median)/scale`
  - target: `(dist(reference,target) - dist(current,target))/scale`
  - context_dependent: 无方向值。
- 数据不足：current、reference 均须达到 Phase 4 窗口最低有效天，基线须 sufficient；否则 `insufficient_data`。
- `out_of_baseline`：`abs(deviation) >= 2.5`（优先级高于方向）。
- `fluctuating`：当前窗口同时存在 balanced 的高/低 z 日（各 >=2 且两边比例 >=0.5，净变化 <1.0 robust z）或当前斜率与净变化方向冲突且幅度过阈值。
- `improving` / `declining`：`direction_change_z >= +0.5` / `<= -0.5`。
- 其他：`stable`。
- 同时计算并写入证据：Theil–Sen 斜率、7 日移动平均、连续高于/低于参考中位数的天数、sign changes、当前/参考日值数组。
- 所有阈值写入规则版本与证据；单日异常值不直接改变 7 天中位数，不触发持续 out_of_baseline 标签。

## 4. 五个维度

- heart：heart_rate、resting_heart_rate、hrv_sdnn
- sleep：sleep_total、sleep_core、sleep_deep、sleep_rem、sleep_awake、sleep_inbed
- fitness：vo2max、workout_count、workout_duration、workout_distance、exercise_time
- activity：steps、active_energy、stand_hours、walking_speed
- vitality：oxygen_saturation、respiratory_rate、wrist_temperature、sleeping_breathing_disturbances、environmental_audio、headphone_audio

维度标签按 worst-important 优先级：
`out_of_baseline > declining > fluctuating > insufficient_data > improving > stable`。
保留所有成员标签、数据不足列表和证据；综合不生成 0–100 健康分。

## 5. 综合状态

- 每个窗口生成 24 metric rows + 5 dimension rows + 1 overall row，共 30 rows。
- overall status：`stable`（稳定）/ `attention`（值得关注）/ `insufficient_data`（数据不足）。
- overall 证据包含：各标签计数、维度状态、top_changes（最多 3 条）、充分/不足指标数与覆盖率、caveats。
- 每条评估带：dimension、metric、period_start/end、当前/参考值、trend_label、deviation、data_sufficiency、rule_version、evidence_json。
- 不做诊断、不宣称因果、不生成医学分数。

## 6. API / CLI

- API：
  - `GET /api/v1/metrics/{metric}/trend?window=7|30|90|365`
  - `GET /api/v1/assessments/overview?window=...`
  - `GET /api/v1/assessments/{dimension}?window=...`（含 heart/sleep/fitness/activity/vitality/overall）
- CLI：`python -m app.analytics.cli assess`（仅重建评估）；`rebuild` 现在同时重建 daily、baselines、assessments。
- 没有新增依赖/迁移；沿用 Phase 2 的 health_assessments 表。

## 7. 自动化测试

- 方向规则覆盖全部核心指标；五个维度覆盖全部 24 指标。
- 方向相反的两个指标（静息心率上升 vs 步数上升）标签不同。
- 单日异常不触发 out_of_baseline/fluctuating；持续偏离触发 out_of_baseline。
- 方向阈值 0.5、out-of-baseline 2.5 的边界测试。
- 目标范围指标（sleep_total）向目标移动 → improving。
- HRV 高于基线 → out_of_baseline，不直接标 improving。
- insufficient_data（current/reference/baseline 缺失）。
- 维度聚合优先级不掩盖异常/缺失。
- rebuild 幂等、确定性、保留其他 rule_version。
- 生成文本禁词扫描（医疗诊断措辞）。
- API / CLI 契约。

## 8. 交付与停止

- `reports/phase-05/self_review.md`、quality report、实际评估输出/验证、测试日志。
- `docs/algorithm/trend-assessment.md`、`docs/decisions/0005-phase-5-trend-rules.md`、README 更新。
- 实际重建后运行 verification；完成后提交，停在 Phase 5，等待 G5 审核，不进入 Phase 6。
