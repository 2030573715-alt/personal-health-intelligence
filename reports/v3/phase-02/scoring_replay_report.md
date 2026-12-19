# V3.0 Phase 02 — 评分引擎真实数据回放报告

- 日期：2026-12-20
- 数据：`data/phi.db` 最新 daily window：当前 30 天 `2026-11-17..2026-12-16`；基线前 90 天 `2026-08-19..2026-11-16`（本轮回退 180 天未触发）。
- 运行版本：`algorithm_version=3.0.0` / `rule_version=factor-rules-3.0.0`；规则文件 `backend/app/analytics/scoring/rules_v3_0.json`（26 因子）。
- 结论：**真实数据回放成功；独立重算 16 个有效因子分、4 个维度分与总分全部一致（0 mismatch）。**

## 1. 实际结果（运行 `python -m app.analytics.cli score`）

| 项目 | 结果 |
|---|---|
| run | id 1，evaluation_date **2026-12-16**，status=`sufficient`，valid_dimension_count=4/4，valid_dimension_weight=1.0 |
| **总分** | **68.99 / 100 → 一般** |
| recovery 基础生命体征与恢复 | **65.42/100 → 一般**；5 个有效因子；因子权重覆盖 0.75；数据覆盖 0.9778 |
| exercise 运动与体能 | **81.26/100 → 比较健康**；4 个有效因子；`partial`（workout_count 无当前数据）；因子权重覆盖 0.6429；数据覆盖 1.0 |
| behavior 日常行为与生活环境 | **62.53/100 → 一般**；4 个有效因子；因子权重覆盖 0.7778；数据覆盖 0.9905 |
| stress 心理与压力状态 | **59.39/100 → 一般**；3 个辅助组合因子有效；因子权重覆盖 0.8；数据覆盖 1.0；`stress_sleep` 依赖睡眠规律性 |
| 因子 | 26 条 FactorAssessment：**16 条参与维度分**，9 条 display_only，1 条 workout_count 因无数据退出；详细值见 `factor_assessments`/API |
| 解释与版本 | 每因子有 baseline/anchors/coverage/exclusion/explanation_code/explanation_json；run 与 factor 行均记录 3.0.0 / factor-rules-3.0.0；`scoring_rule_versions` 1 条 |

关键因子分（0–10）：sleep_total 7.31（比较健康）、hrv_sdnn 5.50（一般）、resting_heart_rate 3.75（不太理想）、respiratory_rate 10.0（状态很好）、wrist_temperature 8.83；steps 7.75、exercise_time 9.21、active_energy 8.05、walking_speed 6.15；sleep_regularity 4.59、stand_hours 8.70、environmental_audio 3.42、headphone_audio 9.18；stress 组合 4.62/5.95/7.90。
`workout_count` = `no_valid_data`（最后 workout 2026-04-15，不补 0）；`oxygen_saturation`、`sleep_structure`、`heart_rate`、`heart_rate_intensity`、`floors_climbed`、`vo2max`、`daylight`、`basal_energy`、`subjective_stress` 均 display_only/未启用，score=null。

## 2. 独立抽样（不复用 scoring engine）

脚本：`reports/v3/phase-02/independent_scoring_check.py`。它只读取规则 JSON、`daily_metrics`、原始睡眠段与已存结果，独立实现：中位数、P25/P75、MAD、IQR/1.349、两种个人锚点、two-sided 带、临床锚点公式，以及从原始睡眠段重建“主睡眠簇”→入睡/醒来偏离分钟→sleep_regularity。结果在 `replay_independent_results.json`。

| 独立检查 | 结果 |
|---|---|
| 直接因子分（含睡眠总时长临床锚点、HRV/RHR/呼吸/腕温/步数/锻炼时长/活动能量/步行速度/站立/声音暴露等） | **与存储分数全部一致**（容差 0.02；current median 1e-4） |
| sleep_regularity 原始睡眠段派生 | 独立得到与存储 4.59 一致（按 180 分钟间隔/最长簇聚类；68/88 夜等见脚本） |
| 3 个 stress 辅助组合 | 独立按源因子平均，与存储一致 |
| 4 个维度 | 独立按有效因子权重归一（8×3+4×3 等）得 65.42 / 81.26 / 62.53 / 59.39，全部一致 |
| 总分 | 0.4×65.42 + 0.3×81.26 + 0.2×62.53 + 0.1×59.39 = **68.99**，一致；valid weight=1.0 |
| 汇总 | **16/16 factor_checks 匹配，4/4 维度匹配，overall 匹配，mismatches=[]** |

独立检查还验证了缺失/展示项：`oxygen_saturation`/`sleep_structure` 等 score=null 且不进入分母；`workout_count` 为 no_valid_data（不是 0 分）。见 `replay_independent_results.json`。

## 3. 确定性/版本

- 相同输入连续执行两次 `score`：factor/dimension/run 内容 digest 完全一致（见 `determinism.txt`）；只保留当前版本的一个 run（旧版本 run 不删）。
- `scoring_rule_versions` 记录 3.0.0 / factor-rules-3.0.0 config_json + path `backend/app/analytics/scoring/rules_v3_0.json` + effective_from + change summary。
- 新增测试：配置契约 4 条、评分引擎 5 条、V3 API 3 条；后端全量 **143 passed**（见 `pytest.txt`），无失败（警告为既有 Starlette httpx，与本阶段无关）。
- 新增评分相关表已由 Alembic 迁移 `351c8772c130` 创建；旧 10 表及数据未改；原 V2 131+ 测试全部保留（合计 143）。

## 4. 边界/缺失测试覆盖

`backend/tests/test_v3_scoring.py` 验证：五档边界连续（0..10 未四舍五入）；个人锚点方向/person，two-sided 全带；临床锚点；重复 rebuild 确定性；只有 1 个维度有效时 overall=null、valid_dimension_weight<0.6 不显示总分；维度 missing factor 不按 0 分（权重 3+3 → 60，不把缺失当 0）；stress 只有 1 个信号时维度不足；display_only 永不计分。`test_v3_api.py` 验证 overview/dimension/factor/current-status/longevity/coverage/devices 的返回、404/422、总分为 null 的契约。

## 5. 限制与本阶段已知问题

- G2 通过不表示 V3.0 UI 已完成（Phase 4–7 后续）。
- 高 display_only 比例使 `factor_weight_coverage` 低于 1（recovery 0.75, exercise 0.64, behavior 0.78）——按设计不伪造权重；UI 必须同时显示数据覆盖与因子权重覆盖。
- `sleep_regularity` 规则敏感；独立复算与存储一致，但规则本身是 V3.0.0 的产品业务规则（180min 聚类，≥3h，Watch 优先），不是临床标准；见数据字典。
- V2 legacy `/assessments/*` 仍保留，不参与 V3 分数；V3 前端切换在 Phase 4–7。
- RHR/HRV 等个人基线分数在 30 天中位数与 90 天基线之间可能存在边界抖动，规则版本化可复现；不宣称临床意义。
