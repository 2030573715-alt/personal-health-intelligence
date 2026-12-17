# Phase 4 实际数据质量报告：每日汇总与个人基线

- 日期：2026-12-17
- 数据：`data/phi.db`（Phase 3 导入的 1,950,277 条 health_samples、65 条 workouts、857 条 activity_summaries；本地/Git 忽略）
- 执行：`cd backend && .venv/bin/python -m app.analytics.cli rebuild`
- 产物：`daily_metrics` **24 个指标、14,896 行**；`health_baselines` **96 行**（30d/90d/365d/all × 24 个指标）
- 算法版本：daily `daily-v1`，baseline `baseline-median-iqr-v1`
- 本阶段未生成趋势标签、assessment 或 AI 文本（Phase 5/6 不做）

## 1. 重建与确定性

| 项目 | 结果 |
|---|---|
| 首次 rebuild | 14,896 daily / 96 baseline；5.88 秒 |
| 第二次 rebuild | 数量与值相同；5.21 秒 |
| 第三次 rebuild | 5.24 秒（JSON elapsed）；排除了 computed_at/id 后，内容 SHA-256 与前一次完全一致：`a7859f1983780e8491f0576da18db4e1767e456c75056dbfe90860289c1a4268` |
| 事务 | `session_scope` 内先重建 daily，再重建 baseline；失败回滚，不提交半套结果 |
| 相位前备份 | `data/backups/phi-phase4-precompute-20261217-125651.db`（Git 忽略） |

## 2. 24 个 daily_metrics 概览

完整数字见 `daily_metric_overview.txt`。

| metric | 单位 | 有效天 | 日期范围 | sample_count 合计 |
|---|---|---:|---|---:|
| `heart_rate` | count/min | 847 | 2024-08-06 – 2026-12-16 | 300368 |
| `resting_heart_rate` | count/min | 813 | 2024-08-06 – 2026-12-16 | 967 |
| `hrv_sdnn` | ms | 824 | 2024-08-29 – 2026-12-16 | 4256 |
| `sleep_total` | min | 831 | 2024-08-08 – 2026-12-16 | 15888 |
| `steps` | count | 1057 | 2023-05-29 – 2026-12-16 | 126444 |
| `active_energy` | kcal | 1058 | 2023-05-29 – 2026-12-16 | 8720 |
| `exercise_time` | min | 857 | 2024-08-11 – 2026-12-16 | 857 |
| `workout_count` | count | 56 | 2024-10-13 – 2026-04-15 | 65 |
| `workout_duration` | min | 56 | 2024-10-13 – 2026-04-15 | 65 |
| `workout_distance` | km | 56 | 2024-10-13 – 2026-04-15 | 65 |
| `vo2max` | mL/min·kg | 76 | 2024-10-13 – 2026-12-15 | 78 |
| `oxygen_saturation` | % | 110 | 2026-08-29 – 2026-12-16 | 2395 |
| `sleep_core` | min | 811 | 2024-08-31 – 2026-12-16 | 9140 |
| `sleep_deep` | min | 809 | 2024-08-31 – 2026-12-16 | 2857 |
| `sleep_rem` | min | 808 | 2024-08-31 – 2026-12-16 | 3754 |
| `sleep_awake` | min | 780 | 2024-08-31 – 2026-12-15 | 3174 |
| `sleep_inbed` | min | 708 | 2024-08-29 – 2026-08-29 | 3541 |
| `stand_hours` | h | 857 | 2024-08-11 – 2026-12-16 | 857 |
| `respiratory_rate` | count/min | 823 | 2024-08-30 – 2026-12-16 | 39194 |
| `walking_speed` | km/h | 1041 | 2023-05-30 – 2026-12-16 | 43376 |
| `environmental_audio` | dBASPL | 829 | 2024-08-29 – 2026-12-16 | 28980 |
| `headphone_audio` | dBASPL | 660 | 2023-06-06 – 2026-12-16 | 27414 |
| `wrist_temperature` | °C | 90 | 2026-08-30 – 2026-12-15 | 107 |
| `sleeping_breathing_disturbances` | count | 39 | 2026-11-07 – 2026-12-16 | 39 |

- 没有有效天的日期不写 daily 行；不补 0。`steps` 只有 1,057 天，不能把没有记录的日期视作每天 0 步。
- 实际 daily `sample_count` 无 0/负值；所选值字段无 null；合理性范围外每日值 **0**。
- `steps` 合并后合计 **8,205,600.7**，1,057 天；与候选规则评估结果一致（`step_rule_evaluation.txt`）。
- `exercise_time`/`stand_hours` 的 0 来自 ActivitySummary 的真实日汇总，不是缺失填充。
- 每日 `sample_count` 是“用于当天指标”的原始样本/摘要/段数，不是全部导入行数；例如 heart_rate 日指标 sample_count 合计 300,368，原始 HR 300,582，差 214 条是 Watch 当日按来源优先级未进入 daily 的其他来源样本（原始行仍保留）。这是每日来源组规则的预期结果。

## 3. 7/30/90/365/all 覆盖（核心指标）

每格为 `valid_days / calendar_days`；**!** 表示有效天低于该窗口最低要求（sufficient=false）。

| metric | 7d | 30d | 90d | 365d | all |
|---|---:|---:|---:|---:|---:|
| `heart_rate` | 7/7 | 30/30 | 90/90 | 363/365 | 847/863 |
| `resting_heart_rate` | 7/7 | 30/30 | 90/90 | 355/365 | 813/863 |
| `hrv_sdnn` | 7/7 | 30/30 | 90/90 | 362/365 | 824/840 |
| `sleep_total` | 7/7 | 30/30 | 90/90 | 358/365 | 831/861 |
| `steps` | 7/7 | 30/30 | 90/90 | 365/365 | 1057/1298 |
| `active_energy` | 7/7 | 30/30 | 90/90 | 365/365 | 1058/1298 |
| `exercise_time` | 7/7 | 30/30 | 90/90 | 365/365 | 857/858 |
| `workout_count` | 2/7 **!** | 3/30 **!** | 3/90 **!** | 9/365 **!** | 56/550 |
| `workout_duration` | 2/7 **!** | 3/30 **!** | 3/90 **!** | 9/365 **!** | 56/550 |
| `workout_distance` | 2/7 **!** | 3/30 **!** | 3/90 **!** | 9/365 **!** | 56/550 |
| `vo2max` | 1/7 **!** | 5/30 **!** | 12/90 **!** | 22/365 **!** | 76/794 |
| `oxygen_saturation` | 7/7 **!** | 30/30 | 90/90 | 110/365 **!** | 110/110 |

最低有效天：

| 窗口 | 最低有效天 |
|---|---:|
| 7 | 4 |
| 30 | 15 |
| 90 | 45 |
| 365 | 180 |
| all | 30 |

- 稀疏指标额外最低 20 天：VO₂ Max、血氧、腕温、睡眠呼吸紊乱；实际阈值取 max(窗口阈值, 20)。
- 覆盖率为 `coverage_ratio = valid_days / calendar_days`；缺失日期在 series `points` 中不存在，不补 0。
- 示例：heart_rate all 847/863 = 98.1%；steps all 1057/1298 = 81.4%；active_energy all 1058/1298 = 81.5%；vo2max all 76 天、30d 仅 5 天，因此 30/90/365d 基线 insufficient，只有 all 足够。

## 4. 基线结果与数据不足窗口

- 96 条基线快照：**80 sufficient / 16 insufficient**。
- 所有 insufficient 行的 `center_value`、`dispersion_*` 均为 null，`valid_day_count`/`sample_count` 保留。
- 基线中位数/IQR 的计算不使用 sample_count 权重；sample_count 仅记录覆盖。

| metric | window | valid_days | 需要 valid_days |
|---|---|---:|---:|
| `oxygen_saturation` | 365 | 110 | 180 |
| `sleeping_breathing_disturbances` | 90 | 39 | 45 |
| `sleeping_breathing_disturbances` | 365 | 39 | 180 |
| `vo2max` | 30 | 5 | 20 |
| `vo2max` | 90 | 12 | 45 |
| `vo2max` | 365 | 22 | 180 |
| `workout_count` | 30 | 3 | 15 |
| `workout_count` | 90 | 3 | 45 |
| `workout_count` | 365 | 9 | 180 |
| `workout_distance` | 30 | 3 | 15 |
| `workout_distance` | 90 | 3 | 45 |
| `workout_distance` | 365 | 9 | 180 |
| `workout_duration` | 30 | 3 | 15 |
| `workout_duration` | 90 | 3 | 45 |
| `workout_duration` | 365 | 9 | 180 |
| `wrist_temperature` | 365 | 90 | 180 |

- 稀疏指标示例（实际）：
  - VO₂ Max：30d 5 天、90d 12 天、365d 22 天（均 insufficient）；all 76 天、中心 47.02 mL/min·kg（供参考，Phase 5 仍需谨慎）。
  - 血氧：30d 30、90d 90、all 110 天有充分基线；365d 只有 110 天 < 180（insufficient）。
  - 睡眠呼吸紊乱：30d 30、all 39 天可算；90d/365d 不足。
  - 运动类：workout_count/duration/distance 的 30d/90d/365d 因只有 3/9 个有 workout 的日期不足；all（56 天）保留并标记样本量/覆盖。
- 完整 96 行见 `baseline_overview.txt`；API `/api/v1/metrics/{metric}/baselines` 同步返回 sufficient、minimum_valid_days、coverage/样本量。

## 5. 实际回溯与口径抽查

- `phase4_verification.txt` → **VERIFY_OK**。
- heart_rate 随机 3 天（seed 20261217）：从原始 Watch-priority 记录重新计算均值、sample_count，和 daily_metrics 完全一致（样例 2024-11-01: 699 samples, mean 102.0097；2026-03-22: 335, 88.8277）。
- 睡眠 2026-12-15 夜：从原始 SleepAnalysis 记录重算 `sleep_total` 405.267 min / 15 段，与 daily 行一致；night 归属正确。
- ActivitySummary 2026-12-15：active_energy 571.59、exercise_time 58.0、stand_hours 14.0，与 daily 值一致。
- heart_rate 30d 基线重算：n=30，median 75.3746，P25 73.7972，P75 77.4361，与 health_baselines 一致。
- 来源优先级、S5/S11 合并、步数区间摊分、睡眠跨夜、ActivitySummary 优先与 fallback、缺失不补零等由 `tests/test_daily_metrics.py` 覆盖。
- 数据质量检查：daily 空值 0、sample_count<=0 0、合理性范围外每日值 0；算法版本只有 `daily-v1`/`baseline-median-iqr-v1`。

## 6. 范围边界

- `health_assessments`、`health_insights` 仍为 0；未实现 Phase 5 trend label、current vs reference 比较、稳定性/异常标签或 AI。
- 本阶段没有新数据库迁移；`alembic check` 返回 `No new upgrade operations detected.`
- 运动类指标只在有 workout 的日期写行；没有 workout 的日期不推断为 0（Phase 5 使用时需结合覆盖说明）。
- baseline 是截至最新数据日期的 snapshot；Phase 5 计算参考期时可用 `compute_baseline(..., end_date=...)`，不要把当前周期混入参考基线。
