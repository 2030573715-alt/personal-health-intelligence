# Phase 05 自审核报告

- 阶段：Phase 5（趋势分析与健康评估引擎）
- 完成时间：2026-12-17（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) Phase 5（第 624 行起）
- 实施计划：[implementation_plan.md](implementation_plan.md)
- 数据质量报告：[quality_report.md](quality_report.md)
- 前置提交：`bd3fe8f`（Phase 4）
- 阶段状态：**Phase 5 完成，G5 自检通过；停在此处等待审核，未进入 Phase 6**

---

## 1. 本阶段目标与完成情况

- 目标：当前/参考周期比较、稳健基线偏离、斜率/移动平均/连续变化、方向规则、六种趋势标签、五个维度、综合状态摘要、可追溯证据、无医学分数/无因果宣称。
- 实际完成：
  - 实现 `trend-v1` 引擎：7/30/90/365 当前窗口；等长前一参考周期；当前周期之前的全部历史基线。
  - 24 个指标和五个维度（+ overall）共 **120 条 `health_assessments`**：96 metric + 20 dimension + 4 overall。
  - 24 个指标都有显式方向规则，12 个核心指标全部有方向；HRV 高值只在个人基线内解释，超基线先 `out_of_baseline`。
  - 实际 96 个 metric 窗口标签：improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient_data 29。
  - 新增 API `/api/v1/metrics/{metric}/trend`、`/api/v1/assessments/overview`、`/api/v1/assessments/{dimension}`；`/api/v1/metrics` 增加 direction/target 元数据。
  - 新增 CLI `assess`；`rebuild` 现在同时重建 daily、baselines、assessments。
  - 新增 Phase 5 测试 15 条；后端总 **79 条全部通过**；Phase 1–4 回归通过；前端 5 条回归通过。
  - **未做 Phase 6**：没有 AI/LLM 调用、health_insights 文本、相关性或因果推断。
  - **未生成 0–100 健康分**；不生成医疗诊断或治疗性结论。
  - 没有新依赖、没有新迁移。

---

## 2. 依赖与约束

| 项目 | 版本/说明 |
|---|---|
| Python | 3.12.7（`backend/.venv`） |
| 新依赖 | 无；动态统计用 Python 标准库（统计、Theil–Sen 纯 Python） |
| SQLAlchemy / Alembic / SQLite | 2.1.10 / 1.20.1 / 3.45.3 |
| lxml | 6.2.1（Phase 3） |
| 迁移 | 无新增；`alembic check` → `No new upgrade operations detected.` |
| 数据库 | `data/phi.db` 本地、Git 忽略；Phase 5 前备份 `data/backups/phi-phase5-preassess-20261217-142719.db` |

---

## 3. 变更文件清单

### 3.1 生产代码

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/app/analytics/assessment_rules.py` | 24 个方向规则、min_scale、目标范围、五维映射、优先级/阈值、版本 | 新增 |
| `backend/app/analytics/assessments.py` | 当前/参考/基线统计、robust z、斜率/MA/连续日、标签、维度/overall 聚合、evidence、重建/查询、CLI 服务 | 新增 |
| `backend/app/api/v1/assessments.py` | overview、dimension、overall API | 新增 |
| `backend/app/schemas/assessments.py` | Assessment / Overview / Dimension detail schema | 新增 |
| `backend/app/analytics/cli.py` | `assess` 子命令；`rebuild` 增加 assessments | 修改 |
| `backend/app/analytics/__init__.py` | 导出 Phase 5 服务 | 修改 |
| `backend/app/api/v1/metrics.py` | 增加 `/{metric}/trend`；指标列表增加 direction/target | 修改 |
| `backend/app/api/v1/router.py` | 挂载 assessments 路由 | 修改 |
| `backend/app/schemas/metrics.py` | direction/target_low/target_high 字段 | 修改 |

### 3.2 测试

| 文件 | 新增测试数 | 说明 |
|---|---:|---|
| `backend/tests/analytics_fixtures.py` | — | 增加 add_daily_value helper |
| `backend/tests/test_assessments.py` | 13 | 方向规则、方向差异、out-of-baseline、边界、单日异常、波动、目标范围、insufficient、聚合、确定性/版本、禁词、summary/边界 |
| `backend/tests/test_assessments_api.py` | 2 | API 契约、404/422/400、维度/overall |
| `backend/tests/test_analytics_cli.py` | 扩展 | `rebuild` 的 assessment 输出 + `assess` 子命令 |

### 3.3 文档与报告

- `docs/algorithm/trend-assessment.md`：窗口、方向、统计、标签、波动、维度、overall、API/CLI。
- `docs/decisions/0005-phase-5-trend-rules.md`：规则决策。
- `docs/data-model/schema.md`：增加 Phase 5 写入约定。
- `README.md`：Phase 5 阶段、实际结果、API/CLI、链接。
- `reports/phase-05/implementation_plan.md`、`quality_report.md`、本自审核。
- 实际证据：`assess_actual.txt`、`assess_actual_second.txt`、`assessments_api_actual_check.txt`、`determinism_check.txt`、`phase5_verification.txt`、`metric_label_matrix.txt`、`dimension_label_matrix.txt`、`preassess_backup.txt`。
- `reports/phase-05/verify_phase5.py`、`metric_label_matrix.txt`、`dimension_label_matrix.txt` 等可复核证据。
- 数据库：`health_assessments` 120 行；`health_insights` 0 行（本地、Git 忽略）。

---

## 4. 实际执行命令

```bash
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence/backend

# 评估前备份
.venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db \
  ../data/backups/phi-phase5-preassess-20261217-142719.db

# 实际重建（执行两次用于内容确定性核验）
.venv/bin/python -m app.analytics.cli assess

# 只读核验
.venv/bin/python ../reports/phase-05/verify_phase5.py

# 实际 API 验证（TestClient）
.venv/bin/python - <<'PY'
from fastapi.testclient import TestClient
from app.main import app
# /assessments/overview?window=30, /metrics/heart_rate/trend?window=30, ...
PY

# 最终检查
.venv/bin/pytest
.venv/bin/python -m compileall -q app tests
.venv/bin/pip check
.venv/bin/alembic check
(cd ../frontend && pnpm test)
```

---

## 5. 测试与验证结果

| 检查 | 结果 | 证据 |
|---|---|---|
| 后端 pytest | **79 passed**，1 个既有 Starlette httpx 警告 | `pytest_phase5.txt` |
| 新增 Phase 5 测试 | 15 条 | 3 test files |
| Phase 1–4 回归 | 64 条通过 | 同一 pytest |
| 前端回归 | 5 passed | `frontend_regression.txt` |
| `pip check` | No broken requirements | `pip_check.txt` |
| `compileall` | 通过 | `compileall.txt` |
| `alembic check` | No new upgrade operations | `alembic_check.txt` |
| 实际 assessments | 120 行（96/20/4） | `assess_actual.txt`、`quality_report.md` |
| 规则版本 | 120 行全部 `trend-v1` | `phase5_verification.txt` |
| 实际标签合计 | improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient 29 | `phase5_verification.txt` |
| 实际窗口 overall | 7d attention/declining；30d attention/fluctuating；90d attention/declining；365d attention/fluctuating | `quality_report.md` |
| 实际维度 | heart/sleep/fitness/activity/vitality 各 4 窗口；fitness 四窗口均 insufficient | `dimension_label_matrix.txt` |
| 实际重算 | 96 metric rows 的 current/reference（192 窗口）有效天与中位数从 daily_metrics 重算一致 | `phase5_verification.txt` |
| 边界/算术 | out-of-baseline z=2.5、direction ±0.5、robust z 算术、维度标签优先级通过 | tests + `phase5_verification.txt` |
| 确定性 | 两次 assess 的内容 SHA-256 一致：`b9b0456f...a5362`（排除 id/created_at） | `determinism_check.txt` |
| 禁词扫描 | 120 行 evidence JSON 禁词命中 0 | `phase5_verification.txt` |
| 实际 API | overview/trend/dimension/overall 200；未知维度/指标 404；错误窗口 400/422 | `assessments_api_actual_check.txt` |
| 单日异常 | 单日 200 bpm 不触发 out_of_baseline/fluctuating，label stable | `test_single_day_outlier...` |
| 数据不足 | insufficient_data 在 current/reference/baseline 缺失时返回，并记录 reasons | `test_insufficient_data...` |
| 版本保留 | rebuild 只替换 `trend-v1`，legacy 版本保留且两次结果一致 | `test_rebuild_assessments...` |

---

## 6. 实际结果

- 4 个窗口的 metric 标签分布：

| window | stable | improving | declining | fluctuating | out_of_baseline | insufficient_data |
|---|---:|---:|---:|---:|---:|---:|
| 7d | 12 | 1 | 2 | 1 | 0 | 8 |
| 30d | 14 | 0 | 0 | 4 | 0 | 6 |
| 90d | 6 | 5 | 2 | 3 | 0 | 8 |
| 365d | 7 | 2 | 0 | 8 | 0 | 7 |

- 五维/整体：
  - overall：7d declining、30d fluctuating、90d declining、365d fluctuating；四窗口均 `attention`（值得关注）。
  - activity：7d declining、30d stable、90d improving、365d fluctuating。
  - heart：7d/30d/365d fluctuating、90d declining；HRV 四个窗口均 fluctuating。
  - sleep：7d declining、30d/90d/365d fluctuating；sleep_inbed 多个窗口 insufficient。
  - vitality：7d data 不足、30d fluctuating、90d declining、365d fluctuating。
  - fitness：四个窗口均 insufficient_data（无足够 workout/vo2max 数据），未被其他指标掩盖。
- 实际 `out_of_baseline` 0 个指标窗口；四个窗口最大 |deviation| 约 1.84，未达到 2.5。机制由边界测试覆盖。
- `health_assessments` 之外：`health_insights` 仍 0；无 AI。
- 所有 120 行 evidence 的禁词（确诊/诊断为/患有/疾病/病因/治疗/治愈/处方/用药）命中 0。

---

## 7. G5 闸门逐项

- [x] **每种核心指标都有明确方向和趋势规则**：12 个核心均有显式 direction（RULE 表）；24 个指标均有规则；方向差异单测通过；HRV 使用个人基线且高于基线先 out_of_baseline。`test_direction_rules_and_dimensions_cover_all_metrics`、`test_rising_resting_heart_rate...`、`test_out_of_baseline...`。
- [x] **单日波动不会直接触发持续异常标签**：当前周期用中位数；fluctuating 需要 high/low 各 ≥2 且双侧平衡，或斜率/净变化冲突；单日 200 bpm 测试仍为 stable。`test_single_day_outlier...`、`test_fluctuating_requires_balanced_both_sides`。
- [x] **数据不足时返回 insufficient_data**：current/reference/baseline 缺失测试；实际 29 个 metric 窗口为 insufficient；证据保留 reasons、valid days、sample_count。
- [x] **同一输入和同一算法版本产生可复现结果**：两次 assess 内容哈希一致；`test_rebuild_assessments_is_deterministic...`；`determinism_check.txt`。
- [x] **每条评估结论能追溯到具体数据**：每个 metric row 的 evidence 含窗口/参考/基线、完整当前/参考日值数组、有效天数、样本量、均值/median/Q1/Q3、阈值、方向、斜率/MA/连续变化；`verify_phase5.py` 重算 192 个 current/reference 窗口。
- [x] **多指标综合不会掩盖单项异常或数据缺失**：维度/overall 按 worst-important 聚合并保留全部成员标签、attention/insufficient 列表；`aggregate_labels` 测试与验证；fitness 始终明确 insufficient，未被掩盖。
- [x] **规则边界有单元测试和边界测试**：out-of-baseline 2.5 两侧（67/68 bpm）、direction ±0.5 两侧（61.4/61.5 bpm）、波动双侧平衡、单日异常、目标范围、insufficient。测试通过。
- [x] **医疗诊断措辞检查通过**：生成 summary/evidence 禁词扫描 0 命中；caveats 明示“统计趋势，不构成医疗建议；不推断因果”；无疾病/治疗/处方类断言。

**G5 结论：通过，等待用户/主控审核；不进入 Phase 6。**

---

## 8. 已知事项与范围说明

- 本阶段基线是 **当前周期之前的全部个人历史**；与 Phase 4 尾部快照（结束于最新 daily 日期）不同，避免当前周期进入基线造成泄漏。二者使用同一 median/IQR 算法；证据记录 baseline 窗口起止。
- 所有方向都是统计解释规则，不是医疗建议。睡眠/血氧目标范围是参考范围；心率/HRV 的解释受活动、个人基线等影响，证据中保留原始日值、覆盖和 caveat。
- 实际未出现 `out_of_baseline`（|z|≥2.5）；这是数据事实，机制由单元/边界测试验证；不是遗漏实现。
- 四个窗口 overall 都是 `attention`，因为存在 declining/fluctuating 指标；这是最严重标签的汇总，不表示医学异常。
- `all` 是 Phase 4 series 的窗口，不作为当前/参考 trend 窗口（不能和等长前一周期比较）；trend API 只接受 7/30/90/365。
- 没有相关系数/因果建模；没有 0–100 分数；没有 AI；没有前端分析页面；未生成 health_insights。
- 没有新依赖/新迁移。`HealthAssessment` 表沿用 Phase 2 模型。
- 摘要正文生成是确定性的固定模板；没有调用 LLM。由于摘要依赖 label 数和成员名，可用同一 evidence 复算。

---

## 9. 方向一致性检查

- 个人历史基线为主：**是**；当前/参考/基线窗口和有效天都在证据中。
- 先看数据质量：**是**；有效天、coverage、样本量、合理性过滤、insufficient_data。
- 不生成医学权威分数：**是**；无 0–100，仅标签与结构化、可追溯证据。
- AI 仅作不必要附加：**是**；未启用 AI，所有评估由确定性规则产生。
- 不做诊断、不推断因果：**是**；CAVEATS 明确，无因果/相关性结论。
- 多指标不掩盖单项：**是**；worst-important 与成员标签保留。
- 是否应暂停：**是**；已停止在 Phase 5，等待审核，不进入 Phase 6。

---

## 10. 下一阶段建议

- 审核通过后再进入 Phase 6（GLM AI 服务）；本阶段没有提前接入 AI Key。
- Phase 6 可只读使用本阶段 `health_assessments`/evidence 与 Phase 4 daily/baseline；所有 AI 文本必须引用可回查的数值/窗口/有效天。
- Phase 6 应继续保留：AI 失败时非 AI 功能可用；不诊断、不声称因果、不把统计标签写成疾病结论。
- 审核前保持 `health_insights` 为空、AI 关闭。
