# V3.0 Phase 01 自审核报告

## 1. 本阶段目标
- 计划目标：建立四维/因子/权重/锚点/最低样本的统一可版本化配置；冻结评分方式与五档/缺失/归一规则；写评分规范和数据字典。
- 实际完成：新增 `rules_v3_0.json`（26 因子、四维 0.40/0.30/0.20/0.10、因子权重、评分方式、方向、锚点、最低样本、版本）；新增 `SCORING_SPEC_V3.md` 与 `FACTOR_DATA_DICTIONARY.md`；新增配置契约测试 4 条。未实现评分引擎（Phase 2 计划）。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `backend/app/analytics/scoring/rules_v3_0.json` | 四维/26 因子权重、评分方式、锚点、最低样本、版本和依据 | 新增 |
| `docs/v3/SCORING_SPEC_V3.md` | 评分层级、当前/基线窗口、锚点公式、评级边界、缺失/覆盖、版本变更 | 新增 |
| `docs/v3/FACTOR_DATA_DICTIONARY.md` | 26 因子口径/权重/最低样本/状态、排除原因、sleep_regularity 规则 | 新增 |
| `backend/tests/test_scoring_config.py` | 权重和评级连续、因子字段/唯一性、展示项不进分、文档同步测试 | 新增 |
| `reports/v3/phase-01/self_review.md` | 本报告 | 新增 |
| `reports/v3/PROGRESS.md`, `docs/known-issues.md` | Phase 1 进度/问题更新 | 修改 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence
backend/.venv/bin/pytest backend/tests/test_scoring_config.py
python3 -c "import json; r=json.load(open('backend/app/analytics/scoring/rules_v3_0.json')); print(len([f for d in r['dimensions'] for f in d['factors']]), sum(d['weight'] for d in r['dimensions']))"
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 配置契约测试 | **4 passed**, 1 warning in 0.01s | `backend/tests/test_scoring_config.py` |
| 维度权重合计 | 0.40 + 0.30 + 0.20 + 0.10 = **1.00** | 配置/测试 |
| 因子数量/权重 | 26 因子；计划权重 recovery 16 / exercise 14 / behavior 9 / stress 10（含展示项） | rules JSON |
| 评级边界 | [0,3) 明显异常 / [3,5) 不太理想 / [5,7) 一般 / [7,9) 比较健康 / [9,10] 状态很好；相邻边界无空档 | 配置/测试 |
| 临床锚点 | 仅 `sleep_total`（V3.0 明示 270→450min）；SpO2 候选 90–98% 保留但**未启用** | rules JSON / SCORING_SPEC |
| display_only 示例 | oxygen_saturation、sleep_structure、heart_rate、vo2max 等 `method=display_only`，引擎约定分数 null 不进分母 | 配置/测试 |

## 5. Gate 逐项检查
- [x] 四维权重合计 100%：配置和测试确认 1.0；见 §4。
- [x] 每个因子均有权重、单位、口径、评分方式和最低样本要求：26 因子全部字段，`test_all_factors_have_required_fields_and_unique_keys` 通过；字典逐项列出。
- [x] 不存在未经说明的临床阈值：仅 V3.0 明示的睡眠总时长锚点作为 clinical_anchor；SpO2 仅为候选不启用；其他用个人稳健基线/展示，依据写在 `basis`。
- [x] display_only 因子不会进入评分：配置标 `display_only`，规范明确分数 null、不进分子/分母；Phase 2 引擎实现并测试。
- [x] 数据不足规则明确：当前 30 天/基线前 90 天（不足回退 180）、最低有效天、正锻炼日/有效周、缺失不补 0；§3/§5 与字典 §3。
- [x] 评级边界连续且无空档：五档 [0,3)→[3,5)→[5,7)→[7,9)→[9,10]；测试边界连续。
- [x] 规则配置可版本化：`algorithm_version=3.0.0`, `rule_version=factor-rules-3.0.0`, `effective_from=2026-12-20`；规则文档载明版本化与变更记录，Phase 2 将写 `scoring_rule_versions` 表。
- [x] 规则文档与配置文件一致：26 个因子 key 均出现在数据字典（测试）；`SCORING_SPEC_V3.md` 与 JSON 权重/锚点/阈值一致；配置测试通过。

**G1：通过。**

## 6. 数据核验
- 使用数据范围：最新 `daily_metrics.local_date=2026-12-16`；当前 30 天 = 2026-11-17..2026-12-16；基线前 90 天（回退 180）待 Phase 2 实跑。
- 有效样本/有效天数：依赖 Phase 0 审计；HRV 824、RHR 813、呼吸 823、睡眠 831 天，腕温 90、SpO2 110、VO2max 76、workout_count 56 天（最后 2026-04-15）。
- 抽样方法：本阶段不计算分数；只配置/口径检查，评分真实回放与独立抽样在 Phase 2。
- 与独立计算的差异：不适用（尚未实现引擎）；V2.1 数字差异已在 Phase 0 `data_audit.md` 登记。

## 7. 未解决问题
- 问题：`sleep_total` 的 V2 日汇总可能含日间睡眠；`sleep_inbed` 只到 2026-08-29；`sleep_structure` 暂只展示不评分（Phase 1 冻结的降级）。
  - 影响：睡眠恢复/压力维度的睡眠信号置信度受限；不能伪造完整性。
  - 处理建议：Phase 2 引擎按配置使用 30 天中位数并如实显示；Phase 3/后续核对原始睡眠分段；保留 V3-KI-04。
- 问题：血氧候选锚点 90–98 未启用；wrist 相对基线需标 S11 阶段。
  - 影响：recovery 的可评因子数/覆盖率降低（按配置为 12/16 计划权重，若腕温有效）。
  - 处理建议：G2 回放中给出实际有效权重/覆盖；不为了凑满而启用未核验阈值。
- 问题：`workout_count` 最近 90 天无记录（最后 2026-04-15），会因 `minimum_valid_weeks=8` 不足退出。
  - 影响：exercise 可评权重降低；显示“数据不足”，不能按 0 次计分。
  - 处理建议：Phase 2 测试缺失/退出；Phase 3 年度趋势说明；V2-KI 保留。
- 问题：`sleep_regularity` 的主睡眠簇规则（≤3h 合并、最长簇）是产品业务规则，需 Phase 2 用真实原始睡眠段验证并对夜间/日间段做抽样；睡眠总时长仍用 V2 daily_total。
  - 影响：作息规律性因子对规则敏感；当前只作为行为维度的一个因子。
  - 处理建议：Phase 2 回放与独立样例、文档披露；必要时在 V3.0.1 调规则升版本，不静默改变 3.0.0。
- 问题：V3.0 初始配置包含一些 display_only 因子无 current 值（sleep_structure、floors、daylight、basal_energy）——没有日汇总/口径。
  - 影响：这些因子不计分，UI 显示数据限制，不留空卡。
  - 处理建议：Phase 5 只对有效/有数据因子渲染卡片；Phase 2 记录 exclusion_reason。

## 8. 方向一致性
- 是否符合 V3.0 产品定位：是，四维、结论先行、个人基线、可解释，不编造临床阈值。
- 是否保留 V2.0 数据链路：是，配置不修改 daily/baseline/旧 assessment；Phase 2 只新增 scoring 表/引擎。
- 是否破坏未来 HealthKit 接入能力：否；指标注册表/数据源可追溯保留。
- 是否存在虚构数据：否，配置不含真实用户分数；所有 thresholds 是文档化的规则锚点。
- 是否存在未经证实的健康结论：无；规范多次声明非诊断；展示项不评分，心理维度限定辅助推断。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G1 通过，用户已授权连续执行）。
- 前置条件：Phase 2 按此配置实现；任何配置变更升版本；用真实数据回放、独立抽样和边界测试验证 G2。
