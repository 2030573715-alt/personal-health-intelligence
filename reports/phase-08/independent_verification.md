# Phase 8 独立抽样验证报告

- 脚本：[scripts/independent_verification.py](scripts/independent_verification.py)（Python + lxml + sqlite3；**不 import 任何 `app.*` 分析代码**）
- 输入：原始 `/Users/a1-6/Downloads/apple_health_export/导出.xml` 与临时库 `/tmp/phi-phase8/db/clean.db`
- 结果：[evidence/independent_verification.txt](evidence/independent_verification.txt) / [independent_verification.json](evidence/independent_verification.json)
- **结论：2,926 项检查，0 mismatch。** 7 个日期 × 当日全部指标 125 行、96 基线、96 metric + 20 dimension + 4 overall 趋势全部一致。

## 1. 验证方法

脚本从原始 XML 流式解析（ECharts 等前端完全不参与），自行实现文档口径：

- 11 个点采样指标：按原始 `startDate` 的本地日期、来源优先级（Watch > iPhone > 其他；walking_speed/headphone_audio 为 iPhone 优先；SpO₂ 为 Watch > 其他 > iPhone）、原始单位换算（SpO₂ ×100）计算 mean/median/min/max/sample_count。
- 6 个睡眠指标：按醒来日归属、舍入 3 位，按类别与来源组选组（Watch > iPhone > 其他）；`sleep_total`=Asleep Core/Deep/REM/Unspecified 之和，不含 Awake/InBed。
- 步数：按 1 分钟桶优先选择来源组（**存在的组中优先级最高**——不是按秒数/贡献大小选组），按分钟摊分后舍入 3 位；sample_count 为选中分钟贡献的 distinct 记录数。
- ActivitySummary 3 个指标（active_energy / exercise_time / stand_hours）：直接读取原始 summary 属性；心跳/睡眠/步数/其它点指标不读 `daily_metrics` 作为输入。
- Workout 3 个指标：按 Asia/Shanghai 开始日期，Workout count、duration 和距离（WorkoutStatistics/DistanceWalkingRunning 单位转换或 totalDistance fallback）。
- 基线：独立用 daily_metrics 日值按文档做合理性过滤、线性插值 P25/P50/P75、各窗口最低有效天与 sparse 下限（VO₂Max/SpO₂/腕温/呼吸紊乱额外 20）。
- 趋势：独立实现 `trend-v1` 的 current/reference 窗口、参考期前的 all 基线、稳健偏离、方向变化 z、波动、优先级与五维 worst-important 聚合；不读 `health_assessments.evidence_json` 来得到标签。

## 2. 日期与维度抽样（总计）

| 日期 | 独立重算并比较的当日指标行数 | 说明 |
|---|---:|---|
| 2026-12-16 | 17 | 最近日期；heart/sleep/activity/vitality |
| 2026-12-10 | 18 | 最近窗口参考；含 SpO₂ 等稀疏项 |
| 2026-03-15 | 17 | 较早日期 |
| 2025-11-15 | 16 | 跨年度 |
| 2024-10-20 | 17 | 最早历史段 |
| 2026-04-12 | 20 | 2 次 workout 日 |
| 2026-04-15 | 20 | 1 次 workout 日 |
| **合计** | **125** | 覆盖 **heart / sleep / fitness / activity / vitality 全部五维**；没有只挑“好看”的指标 |

比较字段：value_mean/value_median/value_min/value_max/value_sum/sample_count；数据库在选中日期有 125 行，oracle 也产生 125 行，无遗漏/多出。

## 3. 结果

| 检查域 | 数量 | 结果 |
|---|---:|---|
| 原始 XML 计数 vs DB | 7 个计数 | 原始顶层 Record 1,950,277 = DB 样本；42 类；9 来源；65 workouts；857 ActivitySummary；另 3 条嵌套计数 |
| 点指标 + 睡眠 + 步数 + summary + workout 日指标 | 125 行（约 1,100 个字段比较） | 全部一致 |
| 个人基线快照 | 96 行（80 sufficient / 16 insufficient） | 全部一致：center/p25/p75、valid_days、sample_count、窗口天数 |
| Metric 趋势 | 96 行（24 指标 × 4 窗口） | 标签、当前/参考中位数、deviation、valid_days、baseline、direction_change_z、slope、fluctuation 等全部一致 |
| 维度聚合 + overall | 20 维度 + 4 overall | 标签与 data_sufficiency、label_counts 全部一致 |
| evidence 数字字段 | 1,152 项 | 全部一致 |
| **脚本总检查** | **2,926** | **0 mismatch（exit 0）** |

趋势 oracle 的 96 条标签合计：stable 39、fluctuating 16、declining 4、improving 8、insufficient_data 29（无 out_of_baseline）；与数据库和 Phase 5 记录一致。

## 4. 测试脚本自身错误的处理（透明记录）

第一版 oracle 的步数分钟桶错误地选择“贡献数值最大的来源组”，与产品文档“存在的组中按 Watch > iPhone > 其他优先级选择”不符，产生了 14 条 steps 数值/计数差异（其他日指标、全部基线/趋势一致）。确认是**验证脚本规则错误而不是产品数据错误**后，将 oracle 改为选择最高优先级的存在组，并重跑：**2,926 项检查 0 mismatch**。

- 第一次（错误 oracle）结果保留：[evidence/independent_verification_first_attempt.txt](evidence/independent_verification_first_attempt.txt) / [.json](evidence/independent_verification_first_attempt.json)
- 最终（正确 oracle）结果：[evidence/independent_verification.txt](evidence/independent_verification.txt) / [.json](evidence/independent_verification.json)
- 产品口径文档：[docs/algorithm/daily-metrics.md](../../docs/algorithm/daily-metrics.md) 4.2 节“每分钟桶选来源优先级最高的组”。

## 5. 复跑

```bash
cd personal-health-intelligence
backend/.venv/bin/python reports/phase-08/scripts/independent_verification.py \
  --db /tmp/phi-phase8/db/clean.db \
  --xml /Users/a1-6/Downloads/apple_health_export/导出.xml \
  --out /tmp/phi-phase8/logs/independent_verification.json
```

需要原始导出路径、全新导入并 rebuild 的 clean.db。脚本只读；不会修改原始 XML 或数据库。正式库也可对照使用（`data/phi.db`），但独立抽样是在临时 clean 库上跑的。
