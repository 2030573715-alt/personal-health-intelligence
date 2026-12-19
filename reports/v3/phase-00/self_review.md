# V3.0 Phase 00 自审核报告

## 1. 本阶段目标
- 计划目标：审计现有 V2.0 仓库、数据、API/UI、数据口径冲突，输出增量迁移方案；不修改业务代码/原始数据。
- 实际完成：完成仓库/数据/API-UI 三项审计；核实覆盖天数、年度趋势、步数去重现状；提出 V3 四维迁移与 V3 表/API/前端/文档计划；记录风险与差异。工作区在 Phase 0 只新增 reports/v3/phase-00 文档及进度/问题文件。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| reports/v3/phase-00/repository_audit.md | 仓库/启动/测试基线/模块复用 | 新增 |
| reports/v3/phase-00/data_audit.md | 表/覆盖/年度复算/步数风险 | 新增 |
| reports/v3/phase-00/api_ui_inventory.md | 现有 API/页面/组件盘点 | 新增 |
| reports/v3/phase-00/migration_plan.md | 保留/修改/新增/退役与 Phase 1–8 计划 | 新增 |
| reports/v3/PROGRESS.md | 当前工作进度（每 Phase 更新） | 新增 |
| docs/known-issues.md | 添加 V3 阶段活跃问题与数据差异 | 修改 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence
git status --short; git log --oneline -3
sqlite3 data/phi.db "select metric,count(*),min(local_date),max(local_date) from daily_metrics group by metric order by count(*) desc;"
sqlite3 data/phi.db "select sample_type,count(*) from health_samples group by sample_type;"
sqlite3 data/phi.db "select count(*),round(sum(value_numeric),2) from health_samples where sample_type='HKQuantityTypeIdentifierStepCount';"
sqlite3 data/phi.db "select round(sum(value_sum),2),count(*) from daily_metrics where metric='steps';"
python3 reports/v3/phase-00 数据审计脚本（只读 SQL：年度分组/均值/中位数/步数）
# 基线测试（Phase 8 已有证据，读取）: 131 passed, 29 passed
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 当前数据库只读审计 | 10 张表计数、24 指标覆盖、年度复算、步数原始/去重汇总完成 | data_audit.md |
| 既有测试基线 | backend 131 passed（Phase 8 记录）；frontend 29 passed | reports/phase-08/evidence |
| 仓库状态 | working tree clean before Phase 0 docs；HEAD 1550231 | repository_audit.md |
| 原始数据未修改 | 只读 SQL/文件检查，无文件写原始路径 | 本轮命令无写操作 |
| 步数风险定位 | 原始 13,873,713 vs 去重 8,205,600.71（1,057 天）；2026-12-16 17,087→9,540.775 | data_audit.md §4 |

## 5. Gate 逐项检查
- [x] 当前仓库、分支、提交状态明确：HEAD 1550231，clean；见 repository_audit.md。
- [x] 数据库与真实数据范围已核实：表计数/24 指标/日期范围/来源见 data_audit.md。
- [x] 已有模块复用清单明确：保留导入/daily/baseline/AI/备份；新增 scoring/v3 UI/API；见 migration_plan.md。
- [x] 步数去重风险已定位：当前按分钟来源优先级，原始 vs 去重差异与 2026-12-16 样例；见 data_audit.md §4。
- [x] 新旧五维/四维冲突已列出：V2五维 vs V3四维映射与 legacy 策略；见 api_ui_inventory.md/ migration_plan.md。
- [x] 没有修改原始数据：只读审计，无原始文件写入。
- [x] 迁移方案不会无故丢失历史数据：旧表/旧 API 保留、新增 V3 表与并行 API；备份/回滚方案见 migration_plan.md。
- [x] 计划与 V3.0 产品目标一致：先结论后证据、四维权重、个人基线、数据诚实、AI 不算分、来源/覆盖可追溯。

**G0：通过。**

## 6. 数据核验
- 数据范围：daily_metrics 2023-05-29 至 2026-12-16；最新 daily 2026-12-16；样本 1,950,277。
- 有效样本/天数：每指标行数见 data_audit.md；稀疏项 SpO2 110、wrist 90、VO2max 76、breathing 39、sleep_inbed 708。
- 抽样方法：完整的 SQL 分组/均值/中位数；步数单日样例 2026-12-16 原始 17,087 vs 去重 9,540.775。
- 与独立计算/ V2.1 的差异：workout_count 50→11→4 一致；VO2max mean 2024→2026 与 V2.1 约 49.0→40.1 一致；RHR mean 61.18→64.28 与 V2.1 的 60.1→64.2 的 2024 值不符（以 DB 为准）；HRV mean 45.54→42.49 与 45.6→42.4 一致；步数平均 7,763.1 与 V2.1 约 7,550 不完全一致（范围未给出的差异待 Phase 3 进一步复算）。
- 年度 2024 为不完整（各项从 2024-08～10 开始），2026 也不完整（到 12-16）；必须标注。

## 7. 未解决问题
- 问题：V2.1 步数约 7,550 与当前日均 7,763.1 有差异；步数无稳定 sync ID 的大多数记录只能靠时间/来源规则。
  - 影响：评分因子锚点若用 step 个人基线，需确保去重口径；不影响当前历史数据本身。
  - 处理建议：Phase 3 做重叠记录审计、去重前后/未判定报告；不直接写死 7,550。
- 问题：V2.1 的 resting_heart_rate 2024 均值（60.1）与 DB 实际 61.18 不符；2026 只剩不完整年度。
  - 影响：年度趋势文案必须以 DB 为准，不能引用旧文数字。
  - 处理建议：Phase 3 `annual_trends_validation.md` 用可复算口径并标注不完整年度。
- 问题：V2 五维 UI/API 与 V3 四维冲突；`sleep_inbed` 覆盖截断；workout_count 最近 90 天无记录；Wrist/SpO2 起始 2026-08。
  - 影响：新评分因子数据不足/不可比，需降级展示；旧五维保留但不能当 V3 用。
  - 处理建议：Phase 1 规则降级、Phase 2/4-6 数据不足状态、Phase 3 年度/步数报告。
- 问题：V2 AI 证据工具仍返回 V2 五维/card 数据。
  - 影响：V3 Phase 7 前不能把 V2 AI 解释当 V3 结果。
  - 处理建议：Phase 7 做 evidence builder 适配并加隔离测试。

## 8. 方向一致性
- 是否符合 V3.0 产品定位：是。Phase 0 只审计，计划围绕四维、基线、结论先行、可追溯。
- 是否保留 V2.0 数据链路：是，导入/daily/baseline 全部保留，前端 V3 用新 API；旧五维只作 legacy。
- 是否破坏未来 HealthKit 接入能力：否，数据模型/导入接口未改动；未来 iOS 路线仍可复用 API。
- 是否存在虚构数据：否，所有数字来自只读 SQL/真实表。
- 是否存在未经证实的健康结论：否；没有输出新健康结论；对 V2.1 差异、稀疏覆盖如实标注。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是（用户已授权 G0 通过后继续）**。
- 前置条件：G1 前冻结四维/因子/权重/锚点配置；不修改原始数据；Phase 1 规则文档与配置一致。
