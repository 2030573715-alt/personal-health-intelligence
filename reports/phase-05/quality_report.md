# Phase 5 实际数据质量报告：趋势评估与综合状态

- 日期：2026-12-17
- 数据：`data/phi.db`（Phase 4 的 14,896 条 daily_metrics、96 条 health_baselines；Phase 3 原始导入数据未变）
- 执行：`cd backend && .venv/bin/python -m app.analytics.cli assess`（也可 `rebuild` 重建 daily/baselines/assessments）
- 规则版本：`trend-v1`
- 产物：`health_assessments` **120 行** = 96 metric + 20 dimension + 4 overall
- 本阶段未调用 AI，`health_insights` 仍为 0；未生成趋势结论以外的 AI 文本或 0–100 健康分

## 1. 实际行数与语义

- 4 个窗口（7/30/90/365）× 24 指标 = 96 metric rows
- 4 个窗口 × 5 维度 = 20 dimension rows
- 4 个窗口 × 1 overall = 4 rows
- 所有行的 `rule_version='trend-v1'`；无重复/异常 label。
- 每个 metric row 包含当前周期/参考周期/基线窗口、有效天、样本量、日值数组、方向、robust z、斜率、7 日移动平均、连续变化、阈值和 insufficient reasons。
- 每条维度/整体行包含成员指标标签、`insufficient_metrics`、`attention_metrics`、label_counts、summary。

## 2. 实际标签分布（96 个指标窗口）

| window | stable | improving | declining | fluctuating | out_of_baseline | insufficient_data |
|---|---:|---:|---:|---:|---:|---:|
| 7d | 12 | 1 | 2 | 1 | 0 | 8 |
| 30d | 14 | 0 | 0 | 4 | 0 | 6 |
| 90d | 6 | 5 | 2 | 3 | 0 | 8 |
| 365d | 7 | 2 | 0 | 8 | 0 | 7 |
| **合计** | **39** | **8** | **4** | **16** | **0** | **29** |

- 当前实际数据没有 |robust z| ≥ 2.5 的指标；`out_of_baseline` 由边界/单测覆盖（实际值最高约 1.84，属于稳定/波动范围）。
- 完整逐指标矩阵：`metric_label_matrix.txt`；维度矩阵：`dimension_label_matrix.txt`。

### 2.1 逐指标标签矩阵（行=metric，列=当前窗口）

指标顺序与 `metric_label_matrix.txt` 一致，下面内容与该文件相同。

```text
metric	7d	30d	90d	365d
active_energy	stable	stable	improving	stable
environmental_audio	stable	stable	declining	fluctuating
exercise_time	improving	stable	improving	stable
headphone_audio	stable	stable	stable	improving
heart_rate	stable	stable	improving	stable
hrv_sdnn	fluctuating	fluctuating	fluctuating	fluctuating
oxygen_saturation	insufficient_data	fluctuating	insufficient_data	insufficient_data
respiratory_rate	stable	stable	stable	stable
resting_heart_rate	stable	stable	declining	stable
sleep_awake	stable	stable	stable	stable
sleep_core	stable	stable	stable	fluctuating
sleep_deep	stable	fluctuating	stable	fluctuating
sleep_inbed	insufficient_data	insufficient_data	insufficient_data	fluctuating
sleep_rem	stable	fluctuating	fluctuating	stable
sleep_total	declining	stable	fluctuating	fluctuating
sleeping_breathing_disturbances	insufficient_data	insufficient_data	insufficient_data	insufficient_data
stand_hours	stable	stable	improving	fluctuating
steps	stable	stable	improving	fluctuating
vo2max	insufficient_data	insufficient_data	insufficient_data	insufficient_data
walking_speed	declining	stable	stable	improving
workout_count	insufficient_data	insufficient_data	insufficient_data	insufficient_data
workout_distance	insufficient_data	insufficient_data	insufficient_data	insufficient_data
workout_duration	insufficient_data	insufficient_data	insufficient_data	insufficient_data
wrist_temperature	insufficient_data	stable	insufficient_data	insufficient_data
```

## 3. 五维度/整体实际标签

```text
dimension	7d	30d	90d	365d
heart	fluctuating	fluctuating	declining	fluctuating
sleep	declining	fluctuating	fluctuating	fluctuating
fitness	insufficient_data	insufficient_data	insufficient_data	insufficient_data
activity	declining	stable	improving	fluctuating
vitality	insufficient_data	fluctuating	declining	fluctuating
overall	declining	fluctuating	declining	fluctuating
```

- 四窗口 overall 均为 `attention`：「值得关注」；7d declining、30d fluctuating、90d declining、365d fluctuating。
- 维度状态：
  - activity：7d declining、30d stable、90d improving、365d fluctuating。
  - heart：4 窗口均 fluctuating 或 declining；HRV 在四个窗口均为 fluctuating。
  - sleep：7d declining、其余 fluctuating；`sleep_inbed` 多个窗口 insufficient，`sleep_total` 7d declining。
  - vitality：7d 数据不足、30d fluctuating、90d declining、365d fluctuating。
  - fitness：四个窗口均 insufficient_data（运动日/vo2max 数据稀疏），未用其他维度掩盖。
- 多指标聚合采用 worst-important：`out_of_baseline > declining > fluctuating > insufficient_data > improving > stable`；所有成员标签/不足列表均保留。

## 4. overall 摘要与 top changes

| window | overall trend_label | overall_status | summary |
|---|---|---|---|
| 7d | declining | attention | 7 天窗口：值得关注。24 项中 3 项偏离个人基线或持续变化：HRV (SDNN)、睡眠总时长、步行速度；其余指标见逐项证据。 |
| 30d | fluctuating | attention | 30 天窗口：值得关注。24 项中 4 项偏离个人基线或持续变化：HRV (SDNN)、血氧、深睡、REM 睡眠；其余指标见逐项证据。 |
| 90d | declining | attention | 90 天窗口：值得关注。24 项中 5 项偏离个人基线或持续变化：静息心率、HRV (SDNN)、睡眠总时长、REM 睡眠等；其余指标见逐项证据。 |
| 365d | fluctuating | attention | 365 天窗口：值得关注。24 项中 8 项偏离个人基线或持续变化：HRV (SDNN)、睡眠总时长、步数、核心睡眠等；其余指标见逐项证据。 |

- top_changes（每窗口最多 3 条）：
  - 7d：sleep_total declining、walking_speed declining、hrv_sdnn fluctuating。
  - 30d：sleep_deep fluctuating、sleep_rem fluctuating、hrv_sdnn fluctuating。
  - 90d：resting_heart_rate declining、environmental_audio declining、hrv_sdnn fluctuating。
  - 365d：environmental_audio fluctuating、sleep_inbed fluctuating、steps fluctuating。
- 所有摘要文本只描述统计趋势；无疾病/治疗/诊断性断言。`verify_phase5.py` 对 120 行 evidence JSON 扫描禁词，命中 **0**。

## 5. 数据充分性与可信度

| window | sufficient metrics | insufficient metrics | attention metrics |
|---|---:|---:|---:|
| 7d | 16 | 8 | 3 |
| 30d | 18 | 6 | 4 |
| 90d | 16 | 8 | 5 |
| 365d | 17 | 7 | 8 |

- 数据不足的典型：VO₂ Max 四窗口均 insufficient；workout_count/duration/distance 四窗口均 insufficient；blood oxygen 7/90/365d insufficient；sleep_inbed 多个窗口；wrist_temperature、sleeping_breathing_disturbances 等稀疏指标。
- 不足时返回 `insufficient_data`，不补 0、不编造当前/参考值；成员值/原因与 data_sufficiency 都写入证据。
- 数据不足指标仍展示可用当前/参考中位数；如证据 reasons 非空，方向不解释。
- 每个 assessment 的 `data_quality`/`dimension`/`overall` 都保留 sufficient/insufficient 计数；`fitness` 明确显示 insufficient_data。
- 非 0 结果不意味着医学异常；只是个人基线下的统计标签。

## 6. 示例：heart_rate 30d 证据链

- period：2026-11-17–2026-12-16（30 天）；参考周期 2026-10-18–2026-11-16。
- baseline（当前周期之前全部历史）：2024-08-06–2026-11-16；有效天 817，中心 84.6243 bpm，P25 76.8107，P75 91.0905；基线 sufficient。
- current median 75.3746，reference median 74.2595，robust z −0.8738，direction `lower_is_better`，label `stable`；当前有效天 30、参考 30。
- 证据含当前/参考日值数组、斜率 −0.0931 日/bpm、7 日均值 75.5857、连续高于/低于参考 21/9 天。
- 该示例可从 `/api/v1/metrics/heart_rate/trend?window=30` 的 `evidence_json` 与 `verify_phase5.py` 独立重算核对。

## 7. 验证

- `phase5_verification.txt` → **VERIFY_OK**：
  - 120 行、rule_version 全为 `trend-v1`；label 全部在允许集合；
  - 全部 96 metric rows 的 current/reference 有效天与中位数从 daily_metrics 重算一致（192 个窗口比对）；
  - deviation 算术、evidence 必要键、sufficient ↔ label 一致性通过；
  - 维度成员、维度标签优先级、overall 标签与状态一致性通过；
  - 禁词扫描 0 命中；top_changes 每窗口 ≤3；
  - 实际 out_of_baseline 0（机制由单测验证）。
- `determinism_check.txt`：两次 `assess` 重建的 assessment 内容哈希一致（排除 id/created_at）：`b9b0456f8fb1822ef846d3ae152fa67addf179bc918e809466be423b527a5362`。
- `assessments_api_actual_check.txt`：实际库 `GET /assessments/overview?window=30` 200，五维与 24 metric_results；`/metrics/heart_rate/trend?window=30` 200；`/assessments/heart?window=30` 200；未知维度/指标 404。
- 自动测试：Phase 5 新增 15 条（共 79 通过）；测试覆盖方向、baseline/证据、单日异常、波动、目标范围、insufficient、维度聚合、确定性、版本保留、禁词、API/CLI。
- `alembic check` 无 schema drift；Phase 5 没有新增依赖/迁移。

## 8. 范围

- 未实现 Phase 6：无 AI、无 health_insights 文本、无外部服务请求。
- 未实现 Phase 7 前端。
- 无 0–100 健康分；无疾病诊断、治疗建议或因果结论。
- 不将同一天不同来源的采样频率直接等权；daily 口径沿用 Phase 4 的来源组与区间规则。
- 不把维度/整体平均值当作可解释健康分数（不同单位不可相加）。
