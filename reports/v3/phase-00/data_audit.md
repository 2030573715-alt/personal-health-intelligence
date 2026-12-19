# V3.0 Phase 0 — 真实数据审计

- 数据库：`data/phi.db`（只读）；值来自 SQLite 实际查询，不引用 V2.1 数字当事实。
- 最新 daily 日期：**2026-12-16**。

## 1. 表计数

| 表 | 当前行数 |
|---|---:|
| health_samples | 1,950,277 |
| workouts | 65 |
| activity_summaries | 857 |
| source_assets | 55 |
| import_batches | 2（1 原始导入 1,950,277；1 重复 0 inserted） |
| daily_metrics | 14,896（24 指标） |
| health_baselines | 96 |
| health_assessments | 120（V2 五维/趋势 legacy） |
| health_insights | 11（3 success + 8 failed） |
| sync_state | 0 |

原始 42 类样本、9 个来源、55 资产；S5/S11 都在 `iWatch` 来源组，不拆指标。真实样本的 `source_record_id` 对 StepCount 只有 130 条（S5）；其余步数无稳定 sync ID，故步数去重不能依赖 ID，只能依赖时间区间/来源优先级。

## 2. 指标覆盖（daily_metrics 实际行数/日期）

| 指标 | 行数 | 首日 | 末日 | 均值 |
|---|---:|---|---|---:|
| active_energy | 1,058 | 2023-05-29 | 2026-12-16 | 352.97 kcal/day |
| steps | 1,057 | 2023-05-29 | 2026-12-16 | 7,763.10 step/day |
| walking_speed | 1,041 | 2023-05-30 | 2026-12-16 | 4.33 km/h |
| exercise_time | 857 | 2024-08-11 | 2026-12-16 | 23.44 min/day |
| stand_hours | 857 | 2024-08-11 | 2026-12-16 | 11.65 h/day |
| heart_rate | 847 | 2024-08-06 | 2026-12-16 | 84.47 count/min |
| sleep_total | 831 | 2024-08-08 | 2026-12-16 | 399.80 min |
| environmental_audio | 829 | 2024-08-29 | 2026-12-16 | 54.27 dBASPL |
| hrv_sdnn | 824 | 2024-08-29 | 2026-12-16 | 43.35 ms |
| respiratory_rate | 823 | 2024-08-30 | 2026-12-16 | 15.53 |
| resting_heart_rate | 813 | 2024-08-06 | 2026-12-16 | 63.62 |
| sleep_core/deep/rem/awake/inbed | 811/809/808/780/708 | 2024-08-31 | 见左侧 | — |
| headphone_audio | 660 | 2023-06-06 | 2026-12-16 | 63.62 dBASPL |
| oxygen_saturation | 110 | 2026-08-29 | 2026-12-16 | 97.11 % |
| wrist_temperature | 90 | 2026-08-30 | 2026-12-15 | 36.07 °C |
| vo2max | 76 | 2024-10-13 | 2026-12-15 | 45.37 |
| workout_count/duration/distance | 56 each | 2024-10-13 | 2026-04-15 | — |
| sleeping_breathing_disturbances | 39 | 2026-11-07 | 2026-12-16 | 1.45 |

**与 V2.1 提供值的差异：** heart_rate 847、resting_heart_rate 813、HRV 824、respiratory 823、sleep 831、SpO2 110、wrist_temperature 90、stand 857、environment_audio 829、headphone 660、VO2max 76 均一致。`active_energy` 实际 1,058 天（V2.1 表里的 1,100 可能指另一能量口径；`HKQuantityTypeIdentifierBasalEnergyBurned` 原始样本 210,078 条但**未**进入 daily_metrics）。`sleep_inbed` 仅 708 天，结束 2026-08-29（P8 已知问题）。`sleeping_breathing_disturbances` 39 天、`oxygen_saturation` 110 天、`wrist_temperature` 90 天属于稀疏，只可条件/展示。

## 3. 年度独立复算（V2.1 线索验证）

范围：日指标按 `local_date` 的日历年分组；2026-12-16 截止，**2026 为不完整年度**。总数用 `value_sum`，其余用 `value_mean`。

| 指标 | 2024 | 2025 | 2026（不完整） | 口径 |
|---|---:|---:|---:|---|
| workout_count | 50 次 (43 有运动日) | 11 次 (10 日) | 4 次 (3 日) | 日之和；年度总和 = 复算的 V2.1 50→11→4 |
| VO₂Max | n=34，mean 49.07 / median 49.09 | n=21，mean 44.60 / median 48.30 | n=21，mean 40.14 / median 40.90 | 日均值再年度汇总；V2.1“49.0→40.1”与 mean 2024→2026 一致 |
| resting_heart_rate | n=142，mean 61.18 / median 61.0 | n=330，mean 63.99 / median 63.0 | n=341，mean 64.28 / median 64.0 | 实际 mean 61.18→64.28；V2.1“60.1→64.2”的 2024 值偏低，不能照抄；以 DB 为准 |
| hrv_sdnn | n=125，mean 45.54 / median 44.45 | n=352，mean 43.42 / median 42.32 | n=347，mean 42.49 / median 41.13 | V2.1“45.6→42.4”与 mean 一致 |

- 2024 各指标只有从 2024-08～10 开始的记录；说明数据包起始不完整，年度数值不是完整自然年。
- 年度范围/统计值/有效天数必须随趋势展示，不能把 2026 当完整年；设备/去重规则变化另见 Phase 3。
- 年度复算脚本输出将作为 Phase 3 `annual_trends_validation.md` 证据。

## 4. 步数现状与风险

当前 V2 的 `steps` 规则（`daily_metrics._step_metrics`）：读取所有 StepCount；按本地 1 分钟桶，每个桶选择**存在的来源中优先级最高**（Watch > iPhone > 其他）的组，不按贡献大小；区间按持续时间分摊；daily = 被选组桶合计；`sample_count` = 贡献了选中分钟的不同原始记录数。文档 `docs/algorithm/daily-metrics.md` §4.2。

- 原始样本 `sum(value_numeric)` = **13,873,713** 步（260,144 条）；当前去重后 `daily_metrics.value_sum` 合计 = **8,205,600.71** 步（1,057 天）；差 5,668,112（约 40.9%）。不是直接相加。
- 抽样 2026-12-16：原始 Watch 9,076 + iPhone 8,011 = 17,087；去重后 9,540.775（57 条贡献记录）。重叠明显，必须按分钟归属。
- 当前全日期平均 7,763.1 步/天；V2.1 提到的“约 7,550”未在 V2.1 文档说明日期范围，当前 DB 复算无法复现该精确值；last-365d 平均 7,301.1、last-90d 8,534.0。差异列表，Phase 3 需进一步核验日期/来源范围，不修改数据来凑数。
- 当前 96% 以上 StepCount 无稳定 sync ID；只能使用时间/来源规则。Phase 3 必须产出去重前后、重叠抽样、无法判定数量。

## 5. 冲突与风险摘要

1. V2 五维（heart/sleep/fitness/activity/vitality）与 V3 四维（recovery/exercise/behavior/stress）并存冲突 → 方案见 `migration_plan.md`。
2. V2 没有评分引擎，也不产生 0–100；V3 需要新表/新规则。
3. `sleep_inbed` 覆盖截断、sleep 总时长可能含日间睡眠（观察到晚间长段 + 午后短段）→ Phase 1 口径核验/已知限制。
4. `workout_count` 最近 90 天无记录（最后 workout 2026-04-15）→ V3 运动频率因子不能凭缺失推断为 0，需按“数据不足/未纳入”处理。
5. `wrist_temperature/oxygen_saturation` 始于 2026-08；要标注稀疏/来源阶段，不能把无历史期当可比。
6. 现有 AI 证据工具基于 V2 五维，Phase 7 需适配 V3。
7. 原始包/数据库没有修改；所有上述统计是只读查询。
