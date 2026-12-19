# V3.0 Phase 02 自审核报告

## 1. 本阶段目标
- 计划目标：实现 V3.0 因子→维度→总分评分引擎、缺失/权重归一/覆盖/解释、规则版本与指定版本重算、真实数据回放、独立抽样与边界测试。
- 实际完成：新增 `analytics/scoring/engine.py`（26 因子，四维加权，缺失不 0 分，总分门槛，stress 至少两信号，sleep_regularity 原始睡眠段派生）；新增 4 张 scoring 表与 Alembic 迁移 `351c8772c130`；CLI `score` 与 `rebuild` 集成；新增只读 `/api/v1/v3/*` 评分/首页/趋势/覆盖/设备端点；真实数据回放总分 68.99（一般）；独立重算 16 因子/4 维度/总分一致；新增 12 条测试，全量 143 passed。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `backend/app/analytics/scoring/engine.py` | 评分引擎、锚点公式、基线/覆盖、sleep_regularity、快照写入 | 新增 |
| `backend/app/analytics/scoring/config.py` | 规则加载/评级/因子查找 | 新增 |
| `backend/app/analytics/scoring/v3_service.py` | V3 overview/detail/factor/current-status/highlights/longevity/coverage/devices 读服务 | 新增 |
| `backend/app/models/v3_assessment.py` | assessment_runs/dimension_assessments/factor_assessments/scoring_rule_versions 模型 | 新增 |
| `backend/app/db/migrations/versions/351c8772c130_add_v3_scoring_tables.py` | 新表 Alembic 迁移 | 新增 |
| `backend/app/api/v1/v3.py`, `api/v1/router.py` | 新 V3 路由（不改旧 V2 API） | 新增/修改 |
| `backend/app/analytics/cli.py` | `score` 命令；`rebuild` 附带评分快照 | 修改 |
| `backend/app/models/__init__.py`, `docs/data-model/schema.md`, `backend/tests/test_migrations.py` | 模型注册/schema 文档/表契约更新 | 修改 |
| `backend/tests/test_v3_scoring.py`, `test_v3_api.py` | 评分与 API 测试 8 条（另配置 4 条在 Phase1） | 新增 |
| `reports/v3/phase-02/*`, `reports/v3/phase-02/independent_scoring_check.py` | 回放/独立核对/测试/报告 | 新增 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence/backend
.venv/bin/alembic upgrade head          # -> 351c8772c130
.venv/bin/python -m app.analytics.cli score
.venv/bin/python -m app.analytics.cli score   # 确定性第二次
.venv/bin/pytest tests/test_v3_scoring.py tests/test_v3_api.py -q
.venv/bin/pytest                       # 143 passed
cd .. && backend/.venv/bin/python reports/v3/phase-02/independent_scoring_check.py
# 重启 uvicorn 并请求 /api/v1/v3/dashboard/current-status, /v3/assessments/recovery, /v3/longevity/cards?window=90 等
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 后端全量 pytest | **143 passed**, 1 既有 warning in 5.68s | `reports/v3/phase-02/pytest.txt` |
| 新增评分/API/配置测试 | 5+3+4 = 12 条通过（含在 143 内） | `backend/tests/test_v3_scoring.py`, `test_v3_api.py`, `test_scoring_config.py` |
| 真实回放 | run 1: 68.99/100 一般；4 维 65.42/81.26/62.53/59.39；16 参与因子 | `scoring_replay_report.md`, `score_rebuild_output.txt` |
| 独立因子/聚合复算 | 16/16 factor、4/4 维度、overall 全部一致，mismatches=[] | `replay_independent_results.json` |
| 确定性 | 两次 rebuild 内容 digest：`877ce4c5…af5337` 相同 | `determinism.txt` |
| 缺失/边界 | overall 至少 2 维且权重 ≥60%；1 维→null；weight 3+3 缺失不计 0 →60；stress 1 信号→null；display_only score=null | `test_v3_scoring.py` |
| 规则版本 | scoring_rule_versions 1 条，run/factor 都是 3.0.0 / factor-rules-3.0.0 | DB 查询/`scoring_replay_report.md` |
| API 契约 | overview/dimension/factor/current-status/highlights/longevity/coverage/devices 均 200；无 snapshot 404；非法 window 422 | `test_v3_api.py` + 手动 curl |

## 5. Gate 逐项检查
- [x] 同一输入与规则版本结果相同：连续两次 digest 一致、只替换当前版本 run。
- [x] 线性锚点计算边界正确：`_personal_anchor_score` 单位测试（higher/lower/two-sided 上下界/中心），sleep/clinical 独立复算。
- [x] 维度内权重重新归一正确：合成例 8×3+4×3 /6 →60；真实 4 维独立重算一致。
- [x] 缺失因子不按 0 分：score=null 不入分母；missing count/valid weight 显式；测试覆盖。
- [x] 缺失维度不按 0 分：exercise 缺失 workout_count 未拉低 exercise；单维度有效 overall=null；总分只按有效维度权重重归一（真实 4 维全有效时正常）。
- [x] 总分最低有效权重门槛正确：至少 2 维且 ≥0.60；测试 `[recovery .4, stress .1]` → null、`[recovery .4, behavior .2]` → 非空。
- [x] 所有分数均可解释、可追溯：FactorAssessment 含 baseline/anchors/coverage/exclusion/explanation_code/explanation；run/factor 版本与 evaluation_date。
- [x] 真实数据回放完成：68.99/一般，4 维及 16 因子。
- [x] 独立抽样计算与系统结果一致或差异已解释：16/16 factor、4/4 维度、overall 一致；保留 `replay_independent_results.json`。
- [x] 算法版本与规则版本正确记录：scoring_rule_versions + run + factor rows；effective_from=2026-12-20。

**G2：通过。**

## 6. 数据核验
- 使用数据范围：当前 30 天 2026-11-17..2026-12-16；基线前 90 天 2026-08-19..2026-11-16（回退 180 未触发）。最新 daily 2026-12-16。
- 有效样本/有效天数：24 指标；逐因子 coverage_json；有效因子 16/26（9 display_only + 1 workout_count 数据不足）。recovery 5 因子/12 有效权重；exercise 4 因子/9；behavior 4 因子/7；stress 3 组合/8。
- 抽样方法：独立脚本独立计算 16 个已参与因子的分数（包含 sleep_regularity 原始睡眠段规则），再用配置权重独立汇总维度/总分；未调用 scoring engine。
- 与独立计算的差异：0 mismatch；`replay_independent_results.json`。
- 限制：display_only 多、权重覆盖率<1；workout_count 无数据不补 0；所有数据来自当前真实 DB，没有写死分数。

## 7. 未解决问题
- 问题：exercise 的 `workout_count` 退出评分（最近 90 天无 workout 记录），`factor_weight_coverage` 0.6429；`factor_weight_coverage` 与 `data_coverage` 明显不同，UI 必须同时展示。
  - 影响：exercise 分数主要基于 steps/exercise_time/active_energy/walking_speed，不能称“完整运动评估”。
  - 处理建议：Phase 4-5 显示覆盖/缺失；Phase 3 年度趋势说明为什么近期无 workout；不补 0。
- 问题：V3 评分中 `sleep_total` 沿用含日间睡眠的 V2 日汇总；`sleep_regularity` 业务规则（180min/3h）未做跨设备样本全量人工复核。
  - 影响：睡眠相关因子置信度受限；有已知 V3-KI-04。
  - 处理建议：Phase 3 /后续做睡眠段抽样；文档/UI 保留 caveat；版本化规则。
- 问题：实际总分 68.99 距 70 边界很近（一般/比较健康）；分数随窗口/基线波动，应显示为连续规则结果，不可作医学分界。
  - 影响：用户可能过度解读评级；需 UI 说明和 caveat。
  - 处理建议：首页显示规则版本、评分说明、非诊断 caveat；不要只给分数。
- 问题：V3 新接口 `/api/v1/v3/*` 尚未有前端接入（Phase 4-7）；旧 V2 五维 API 保留。
  - 影响：目前 V3 只能 API 验证；旧 UI 仍显示 V2 状态。
  - 处理建议：Phase 4 起新 UI 迁移；旧五维仅 legacy。
- 问题：`workout_count` 的 `minimum_valid_weeks` 逻辑当前是唯一特殊阈值，其他条件规则（positive days 等）待真实多样性数据检验。
  - 影响：常规数据可工作，边界数据可能走不同路径。
  - 处理建议：持续补充边界测试（Phase 3/8）。
- 问题：Phase 2 的 baseline fallback 180 在真实数据未触发（主 90 天足够），所以 180 分支只有单元测试逻辑，尚未有真实数据覆盖。
  - 影响：回退路径证据有限。
  - 处理建议：Phase 3 用稀疏指标/日期回放验证回退。

## 8. 方向一致性
- 是否符合 V3.0 产品定位：是，四维评分、先结论后证据；因子分数和总分可解释；不含诊断。
- 是否保留 V2.0 数据链路：是，不改 V2 daily/baseline/health_assessments 数据；新增 V3 快照与 V3 API。
- 是否破坏未来 HealthKit 接入能力：否，标准化数据源/指标注册表未破坏；V3 只读取现有表。
- 是否存在虚构数据：否，所有分数来自真实 DB；独立脚本从原始睡眠段重算一致。
- 是否存在未经证实的健康结论：否；没有新增诊断/因果；锚点明示为产品规则；缺失未 0 分。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G2 通过，用户已授权连续执行）。
- 前置条件：Phase 3 审计步数/数据口径并重算；Phase 4 前端只消费 V3 API；如有配置调整必须升 rule_version。
