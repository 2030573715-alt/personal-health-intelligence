# V3.0 Phase 03 — 步数去重验证报告

- 数据：`data/phi.db`；`HKQuantityTypeIdentifierStepCount` 260,144 条；只读审计脚本 `step_dedup_audit.py`。
- 结论：**当前按分钟来源优先级去重规则可复现；逐日与 daily_metrics 完全一致（1057 天，0 mismatch）；未修改原始数据。**

| 验证点 | 实测结果 |
|---|---:|
| Watch+iPhone 同分钟重叠 | 117,453 分钟（38.1% 的覆盖分钟）同时有多来源组 |
| 原始全组相加 vs 去重 | 13,873,713.00 → 8,205,600.72（下降 40.86%） |
| 日均步数 | 7,763.1（中位 7,031.5，1,057 天）；last-365d 7,301.1；last-90d 8,534.0 |
| 与 daily_metrics 对比 | 逐日 0 不一致 |
| 样例 2026-12-16 | 17,160.614 → 9,540.775；132 重叠分钟；13 同组多记录分钟 |
| 样例 2024-10-20 | 13,033.186 → 7,676.505；108 重叠分钟；89 同组多记录分钟 |
| 同组多记录分钟（待判定标记，不删除） | 55,217 分钟 |
| 稳定 source_record_id | StepCount 有 130/260,144（只 S5）；其余只能用时间/来源规则 |
| 2024-11-24 | 重叠最多日（541 分钟） |

## 1. 实现规则

见 [docs/v3/STEP_DEDUP_RULES.md](../../../docs/v3/STEP_DEDUP_RULES.md)（按分钟摊分 + 来源组 Watch > iPhone > 其他）。不是 raw sum，也不是 day-max；S5/S11 合并为 Watch 组；Python 规则原有实现 `daily_metrics._step_metrics` 被独立审计。

## 2. 无法判定/未静默删除

- `same_group_multi_record_minutes=55,217`（同来源组 >1 条记录同分钟重叠的分钟数）被记录为待判定标记，未删除任何记录/样本。当前规则将同组的分段合计作为该组分钟贡献；不声称这些分钟已被“逐条重复确认”。
- 未发现 raw vs daily 不一致；未发现需要回滚的已发布结果；已通过真实 rebuild 验证 daily/baseline/assessment/scoring digest 不变（`rebuild_comparison.txt`）。

## 3. 与 V2.1 的差异

V2.1 文档给出的“去重后日均约 7,550”没有注明范围；当前 DB 实算为 7,763.1（所有有 step 日期）/ 7,301.1（last-365d）/ 8,534.0（last-90d）/ 2026年 7,151.9，无法精确复现。依据 V3.0：“如当前数据库统计与上述数字不同，以数据库真实结果为准并解释差异”，本阶段保留 DB 实算，不用 7,550 写死。V2.1 静息心率 2024 的 60.1 也与 DB 61.18 不符（以 DB 为准，见 annual_trends_validation）。

## 4. 可复现命令

```bash
backend/.venv/bin/python reports/v3/phase-03/step_dedup_audit.py
cd backend && .venv/bin/python -m app.analytics.cli rebuild
```

审计为只读；rebuild 后 digest 与 rebuild 前一致。原导入 XML 未修改；Phase 8 重复导入的幂等证据仍有效（第二阶段 0 inserted，duplicated 1,950,277）。
