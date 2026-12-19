# V3.0 步数去重规则与验证记录

- 日期：2026-12-20（Phase 3）
- 对象：`HKQuantityTypeIdentifierStepCount`（260,144 条原始顶层样本；6 个 source_name）
- 现有实现：`backend/app/analytics/daily_metrics.py` 的 `_step_metrics`（V2 `daily-v1`，Phase 4 定稿）；Phase 3 重新审计验证，**不改变算法**（V3.0.0 `daily-v1` 可复现）。
- 规则/证据：[step_dedup_audit.py](../../reports/v3/phase-03/step_dedup_audit.py)、[dedup_validation.md](../../reports/v3/phase-03/dedup_validation.md)、[step_dedup_audit_results.json](../../reports/v3/phase-03/step_dedup_audit_results.json)

## 1. 规则（确定、可回放）

1. 取所有 `sample_type=HKQuantityTypeIdentifierStepCount`、`value_numeric` 有限且 ≥0 的 `health_samples`。
2. 用每条记录的 `start_time_utc` / `end_time_utc` 与 `original_tz_offset_minutes`（缺失按 480）换算本地时间。
3. 按每条记录持续时间，把它等比例摊到一个或多个本地 **1 分钟桶**；每个桶中同一来源组的值相加。
4. 对每个分钟桶，在**存在的来源组**中按优先级选一个：**Watch（S5/S11 合并）> iPhone > 其他**；使用该组在该分钟的值，不按贡献大小、样本数或“记录条数”加权。不是直接相加，也不是按日 max。
5. 每日值 = 该日所有被选中分钟值之和，保留 3 位小数；`sample_count` = 至少贡献一个被选分钟的不同 `health_samples.id` 数。
6. 无观测日期没有行，不补 0；缺失不推断为 0 步。原始样本与来源/设备信息不删除。
7. 原始数据中有稳定 `source_record_id` 的 StepCount 仅 130/260,144 条（S5）；其余没有稳定 ID，因此不能用 ID 去重，只能按时间/来源/设备规则；所有来源组、时间、设备均保留在原始表用于审计。
8. `source_group` 归类：source/device 含 iWatch/Watch/Apple Watch → Watch；含 iPhone → iPhone；其他（华为、Keep 等）→ other。S5 与 S11 永远同组，不拆指标。

**为什么是优先级而非贡献最大**：既有 Phase 4 评估（`reports/phase-04/step_rule_evaluation.txt`）在真实数据上比较了 raw 相加、day-max、Watch-first 和分钟摊分；分钟优先级规则避免了 Watch+iPhone 同一活动的双计，同时保留同组内不同记录的分段贡献。本阶段审计确认其可回放、与 `daily_metrics` 完全一致。

## 2. 审计结果（只读复算，实际 DB）

| 项目 | 值 |
|---|---:|
| StepCount 原始记录 | 260,144（无效 0） |
| 覆盖分钟桶 | 308,259 |
| 同时存在 ≥2 来源组的分钟 | 117,453（38.1%） |
| 仅 Watch / 仅 iPhone / 仅 other 分钟 | 131,461 / 57,921 / 1,424 |
| 同来源组内 >1 条记录重叠的分钟桶（待判定标记） | **55,217** |
| 原始按分钟全组相加总步数 | 13,873,713.00 |
| 当前分钟优先级去重总步数 | 8,205,600.72 |
| 差值 / 降幅 | 5,668,112.28 / 40.86% |
| 去重后有步数日期数 | 1,057 |
| 日均 / 日中位数 | **7,763.1 / 7,031.5** |
| 与 `daily_metrics.value_sum` 逐日不一致天数 | **0**（1057 天全部精确到 0.01 内） |
| 重叠最多的一天 | 2024-11-24，541 分钟 |
| 2026-12-16 样例 | 全组原始和 17,160.614 → 去重 9,540.775；132 个重叠分钟；13 个同组多记录分钟 |
| 2024-10-20 样例 | 13,033.186 → 7,676.505；108 个重叠分钟；89 个同组多记录分钟 |

**未判定/不静默删除**：55,217 个“同来源组内多条记录同分钟”的分钟桶保留为审计标记，未擅自删除任何秒级贡献。其多为同组的分段/多条记录，需要更细的原始元数据才能判断；当前规则按同组相加（符合 Apple Health 同源多段合计）并在报告披露，后续如要改为“同组仅最高优先级单条”必须升 `daily-v1` 版本并独立验证，不能静默更改历史。

## 3. V2.1 “约 7,550 步”差异

- V2.1 未说明这个数字的日期范围；当前数据库实际（完整日集合）日均 **7,763.1**、median 7,031.5；last-365d 7,301.1、last-90d 8,534.0、2026 年 7,151.9；均不能复现 7,550。**以当前 DB 和规则复算为准**，没有为了凑 7,550 写死或调整规则。
- 原始总和 13,873,713 vs 去重 8,205,600.72 的 40.86% 降幅与“V2.1 指出去重重要”相符；日均差异 213 步（约 2.8%）属于范围/期次差异，不影响“不是直接相加”的结论。

## 4. 测试与重建

- 既有单元测试 `backend/tests/test_daily_metrics.py::test_steps_interval_proration_and_per_minute_priority` 覆盖区间摊分/分钟来源优先级/sample_count；Phase 8 独立验证（125 日指标包含 7 天 steps）在原始 XML 与 DB 上 2,926 检查 0 mismatch。
- Phase 3 重新在真实库执行 `analytics.cli rebuild`（6.84s），daily/baseline/assessment/scoring digest 与 rebuild 前完全一致（`reports/v3/phase-03/rebuild_comparison.txt`），说明步骤可从标准化样本重建、没有用旧值硬写。
- 原始 XML 未修改；导入幂等由 Phase 8 重复导入验证（records_inserted=0, skipped=1,950,277）。Phase 3 没有改导入算法。
- 结论：**当前规则保留，属于 V3.0.0 `daily-v1`；不新增静默改动；同组重叠作为已知待判定项继续披露。**
