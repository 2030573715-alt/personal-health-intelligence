# V3.0 Phase 03 自审核报告

## 1. 本阶段目标
- 计划目标：审计 Watch+iPhone 步数来源/时间重叠；验证去重规则、重建日汇总/基线；独立复算年度趋势；产出规则与验证报告；不修改原始 XML。
- 实际完成：只读审计 260,144 条 StepCount / 308,259 个分钟桶；确认现状分钟优先级去重与 `daily_metrics` 逐日完全一致（1057 天 0 mismatch）；量化 117,453 重叠分钟、55,217 同组多记录待判定分钟（未删除）；raw 13,873,713 → 去重 8,205,600.72（-40.86%）；重建 daily/baseline/assessment/scoring，digest 不变；完成 workout_count 50→11→4、VO2Max、RHR、HRV 年度复算并披露 V2.1 差异。**未改变步数算法/原始数据。**

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `docs/v3/STEP_DEDUP_RULES.md` | 步数去重规则、数据/样例/待判定项、V2.1 差异 | 新增 |
| `reports/v3/phase-03/dedup_validation.md` | 去重验证报告 | 新增 |
| `reports/v3/phase-03/annual_trends_validation.md` | 年度独立复算报告 | 新增 |
| `reports/v3/phase-03/step_dedup_audit.py`, `step_dedup_audit_results.json` | 只读重叠审计 | 新增 |
| `reports/v3/phase-03/annual_trends_audit.py`, `annual_trends_audit_results.json` | 年度复算 | 新增 |
| `reports/v3/phase-03/rebuild_comparison.txt`, `rebuild_output.txt`, `step_dedup_audit_output.txt`, `annual_trends_audit_output.txt` | 重建/审计证据 | 新增 |
| `reports/v3/PROGRESS.md`, `docs/known-issues.md` | Phase 3 进度与问题更新 | 修改 |
| `backend/app/**` | **未修改**（沿用 daily-v1 步数规则） | — |

## 3. 实际执行命令
```bash
backend/.venv/bin/python reports/v3/phase-03/step_dedup_audit.py
backend/.venv/bin/python reports/v3/phase-03/annual_trends_audit.py
cd backend && .venv/bin/python -m app.analytics.cli rebuild > /tmp/v3_phase3_rebuild.txt
# 重建前后 SQL 内容 digest 比较 -> rebuild_comparison.txt
```
全部只读查询 + 常规 rebuild（不改原始数据；重建仅重算分析表）。

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 步数审计 | 260,144 records / 308,259 minutes；raw 13,873,713 → dedup 8,205,600.72（-40.86%）；日均 7,763.1 | `step_dedup_audit_results.json` |
| 去重 vs daily_metrics | 1057 天，逐日 0 mismatch | 同上 |
| 重叠 | 117,453 分钟多来源组；同组多记录 55,217 分钟（标记不删除） | 同上 |
| rebuild | real 6.84s；重建前后 daily/baseline/legacy assessment/scoring digest 相同 | `rebuild_comparison.txt` |
| 年度复算 | workout_count 50→11→4 一致；VO2Max 49.07→44.60→40.14；HRV 45.54→43.42→42.49；RHR 61.18→63.99→64.28 | `annual_trends_audit_results.json` |
| 既有步数测试 | `test_steps_interval_proration_and_per_minute_priority` 通过（在 143 全量中） | Phase 8/Phase 2 日志 |
| V2.1 差异 | 步数 7,550（无范围）无法复现；RHR 2024 60.1 vs DB 61.18；以 DB 为准并说明 | dedup_validation §3 / annual_trends_validation |

## 5. Gate 逐项检查
- [x] 去重逻辑有明确规则和测试：规则文档 §1；`_step_metrics` 原实现 + 现有单测 + Phase 8 独立 XML 验证；审计脚本。
- [x] 去重前后数据量差异可解释：raw 13,873,713 vs dedup 8,205,600.72；40.86% 差值来自 117,453 多来源重叠分钟；逐日与 DB 一致。
- [x] Watch+iPhone 重叠记录已抽样核验：2026-12-16 132 重叠分钟（raw 17,160.614→9,540.775）、2024-10-20 108 分钟；全量统计。
- [x] 不确定记录未被静默删除：同组多记录 55,217 分钟仅标记、不删除、在规则/报告披露；无 raw/daily 不一致。
- [x] 每日汇总可从标准化样本重建：真实 rebuild 6.84s；前后 digest 完全一致；仅重算分析表。
- [x] 个人基线已按正确口径重算：rebuild 包含 baseline rebuild，digest 未变（daily-v1 未改）。
- [x] 年度趋势统计口径清晰：自然年、workout_count sum、其他 mean/median、valid_days、2024/2026 不完整；见 annual 报告。
- [x] 重复导入不会再次增加记录：Phase 8 证据 retained（同包 0 inserted / 1,950,277 duplicates），本次未改导入。
- [x] 原始数据未被修改：只读审计，无写原始路径；`STEP_DEDUP_RULES.md` 记录规则。

**G3：通过。**

## 6. 数据核验
- 使用数据范围：StepCount 2023-05-29..2026-12-16；日均 = 1,057 天；年度 2024–2026（最新 2026-12-16）。
- 有效样本/天数：260,144 条；minute 308,259；有步数日期 1,057；样本含 S5/S11/iPhoneX/iPhone15pm/华为/Keep。
- 抽样方法：全量 260,144 条由独立脚本按文档逐分钟重算（不是只抽样一个日期）；年度逐指标按 local_date 逐年重新分组；样例 2026-12-16、2024-10-20。
- 与独立计算/旧值差异：分钟去重与 daily 0 差异；V2.1 日 7,550 与 RHR 60.1 无法复现并解释；无历史数据被改。

## 7. 未解决问题
- 问题：同来源组 >1 记录同分钟的 55,217 个分钟桶仍作为“待判定”标记；目前按同组相加。
  - 影响：无法保证这部分不存在同组重复；可能导致部分步数偏高。
  - 处理建议：后续用元数据/同步 ID/记录粒度做细分审计；改动必须升 `daily-v1` 版本并全量回放；本次不静默删除。
- 问题：2024/2026 年度不完整；2024 数据从 8～10 月开始；设备从 S5 到 S11 重叠/切换。
  - 影响：年度比较不能直接解读为全年变化。
  - 处理建议：G6 长期趋势 UI 显示年度不完整标签/设备注记；年度 API 带 `is_complete_year`。
- 问题：V2.1 静态数字与 DB 有差异（步数 7,550、RHR 2024 60.1）。
  - 影响：文档旧引用不可直接使用。
  - 处理建议：README/后续文档用本报告 DB 实算；不写死旧数字。
- 问题：`sleep_total` 可能含日间睡眠、`sleep_inbed` 截至 2026-08-29（Phase 0 V3-KI-04 未关闭）；Phase 3 未改。
  - 影响：睡眠相关因子置信度。
  - 处理建议：评分使用 30d 中位数并展示 caveat；后续版本审计原始睡眠段。
- 问题：`workout_count` 最近 90 天为 0 行（最后 2026-04-15），按缺失退出评分；年度复算已说明。
  - 影响：运动频率因子不可评。
  - 处理建议：不补 0；UI 显示数据不足。

## 8. 方向一致性
- 是否符合 V3.0 产品定位：是；数据诚实，不制造 7,550/补 0；只按真实去重规则报告。
- 是否保留 V2.0 数据链路：是；`daily-v1`/`daily_metrics`/`health_baselines` 未破坏，rebuild digest 不变。
- 是否破坏未来 HealthKit 接入能力：否；采样来源/设备字段保留。
- 是否存在虚构数据：否；全量 SQL/原始样本审计。
- 是否存在未经证实的健康结论：否（只有数据质量/年度趋势统计与 caveat）。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G3 通过，用户已授权连续执行）。
- 前置条件：Phase 4 首页使用 Phase 2 的 V3 API 与 Phase 3 已审计的数据；不展示 0 分缺失；标注数据日期、覆盖与不完整年度。
