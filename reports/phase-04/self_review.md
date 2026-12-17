# Phase 04 自审核报告

- 阶段：Phase 4（每日汇总与个人基线）
- 完成时间：2026-12-17（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) Phase 4（第 600 行起）
- 实施计划：[implementation_plan.md](implementation_plan.md)
- 数据质量报告：[quality_report.md](quality_report.md)
- 前置提交：`31e528f`（Phase 3）
- 阶段状态：**Phase 4 完成，G4 自检通过；停在此处等待审核，未进入 Phase 5**

---

## 1. 本阶段目标与完成情况

- 目标：定义 24 个指标的 daily 汇总口径；点采样与区间/总量指标分开处理；有效天/覆盖率可查询；个人基线算法及版本；缺失不补零；稀疏指标最低样本要求。
- 实际完成：
  - `daily_metrics` **24 个指标、14,896 行**；`health_baselines` **96 行**（30d/90d/365d/all × 24 指标）。
  - 12 个核心指标 + 12 个辅助指标；核心指标全部有真实数据日值。
  - 建立 `daily-v1` 与 `baseline-median-iqr-v1` 版本。
  - API：`GET /api/v1/metrics`、`GET /api/v1/metrics/{metric}/series?window=7|30|90|365|all`、`GET /api/v1/metrics/{metric}/baselines`。
  - 增加 CLI：`python -m app.analytics.cli rebuild`；事务内重建 daily + baseline；连续三次重建内容确定性一致。
  - 新增 Phase 4 测试 15 条；后端总测试 **64 条全部通过**；Phase 1–3 回归通过；前端回归 5 条通过。
  - **未做 Phase 5**：没有 trend label、current vs reference 比较、health assessments/insights 或 AI 文本。
  - 未修改数据库 schema；没有新增依赖。

---

## 2. 依赖与约束

| 项目 | 版本/说明 |
|---|---|
| Python | 3.12.7（`backend/.venv`） |
| 新增依赖 | 无（中位数/IQR 用 Python 标准库实现，避免为了简单基线与百分位新增 NumPy） |
| SQLAlchemy / Alembic / SQLite | 2.1.10 / 1.20.1 / 3.45.3 |
| `lxml` | 6.2.1（Phase 3 已有） |
| 前端 | 未变；`pnpm test` 5 passed |
| 数据库迁移 | 无新迁移；`alembic check` → `No new upgrade operations detected.` |

原始健康数据只读；`data/phi.db`、`data/backups/` 均被 Git 忽略。

---

## 3. 变更文件清单

### 3.1 分析/查询代码

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/app/analytics/metrics.py` | 24 个指标注册表、单位、value_field、来源优先级、合理性范围、阈值、算法版本 | 新增 |
| `backend/app/analytics/daily_metrics.py` | 点指标聚合、睡眠醒来日归属、步数区间摊分分钟优先级、ActivitySummary 优先/fallback、Workout 日汇总 | 新增 |
| `backend/app/analytics/baselines.py` | 中位数/P25/P75、有效性过滤、有效天阈值、版本化重建 | 新增 |
| `backend/app/analytics/queries.py` | 7/30/90/365/all series、coverage、可用性查询 | 新增 |
| `backend/app/analytics/cli.py` | `rebuild` CLI | 新增 |
| `backend/app/analytics/__init__.py` | 导出 Phase 4 接口 | 修改 |
| `backend/app/api/v1/metrics.py` | metrics API | 新增 |
| `backend/app/api/v1/router.py` | 挂载 metrics 路由 | 修改 |
| `backend/app/schemas/metrics.py` | 指标/序列/基线 Pydantic schema | 新增 |

### 3.2 测试

| 文件 | 新增测试数 | 说明 |
|---|---:|---|
| `backend/tests/analytics_fixtures.py` | — | 本地时间/样本 helper |
| `backend/tests/test_daily_metrics.py` | 5 | 来源优先级、睡眠、步数、summary/fallback/workout、血氧/幂等 |
| `backend/tests/test_baselines.py` | 7 | 中位数/IQR、有效性过滤、稀疏阈值、日值等权、窗口/版本、无数据 |
| `backend/tests/test_metrics_api.py` | 2 | 列表/序列/覆盖/基线、缺日不补零、错误路径 |
| `backend/tests/test_analytics_cli.py` | 1 | CLI rebuild 及事务会话 |

### 3.3 文档与报告

- `docs/algorithm/daily-metrics.md`：指标表、来源优先级、步数候选规则评估、睡眠/区间规则、缺失处理、阈值。
- `docs/algorithm/baselines.md`：基线算法、有效性范围、窗口阈值、版本、限制。
- `docs/decisions/0004-phase-4-metrics.md`：Phase 4 设计决策。
- `docs/data-model/schema.md`：追加 Phase 4 数据写入约定。
- `README.md`：当前阶段、实际结果、重建/API 用法、文档链接。
- `reports/phase-04/implementation_plan.md`、`quality_report.md`、本自审核。
- 证据：`rebuild_actual*.txt`、`step_rule_evaluation.txt`、`coverage_overview.txt`、`phase4_verification.txt`、`determinism_check.txt`、`metrics_api_actual_check.txt`、`baseline_overview.txt`、`daily_metric_overview.txt`、测试/检查日志等。
- `data/backups/phi-phase4-precompute-20261217-125651.db`（Git 忽略）。
- `data/phi.db` 的 `daily_metrics` 14,896 行、`health_baselines` 96 行（本地、Git 忽略）。

---

## 4. 实际执行命令

```bash
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence/backend

# Phase 4 前备份（导入后 1.2 GB 库）
.venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db \
  ../data/backups/phi-phase4-precompute-20261217-125651.db

# 实际重建（含 daily + baseline；共执行三次）
time .venv/bin/python -m app.analytics.cli rebuild

# 实际数据核验
.venv/bin/python ../reports/phase-04/verify_phase4.py

# 实际 API 读取
.venv/bin/python - <<'PY'
from fastapi.testclient import TestClient
from app.main import app
# GET /api/v1/metrics, heart_rate series, heart_rate/vo2max baselines
PY

# 最终检查
.venv/bin/pytest
.venv/bin/python -m compileall -q app tests
.venv/bin/pip check
.venv/bin/alembic check
(cd ../frontend && pnpm test)
```

---

## 5. 测试结果

| 检查 | 结果 | 证据 |
|---|---|---|
| 后端 pytest | **64 passed**，1 个既有 Starlette `httpx` 弃用警告 | `pytest_phase4.txt` |
| 新增 Phase 4 测试 | 15 条；覆盖 daily/summary/sleep/steps/baseline/API/CLI | 5 test files |
| Phase 1–3 回归 | 49 条均通过 | 同一 pytest |
| 前端回归 | 5 passed | `frontend_regression.txt` |
| `pip check` | No broken requirements | `pip_check.txt` |
| `compileall` | 通过 | `compileall.txt` |
| `alembic check` | No new upgrade operations | `alembic_check.txt` |
| 实际 daily_metrics | **24 指标、14,896 行** | `rebuild_actual*.txt`、`daily_metric_overview.txt` |
| 实际 health_baselines | **96 行；80 sufficient / 16 insufficient** | `rebuild_actual*.txt`、`baseline_overview.txt` |
| 步数合并回算 | 8,205,600.7；1,057 天；与候选规则评估一致 | `step_rule_evaluation.txt`、`phase4_verification.txt` |
| 确定性 | 三次 rebuild，daily/baseline 内容 SHA-256 一致（排除 computed_at/id） | `determinism_check.txt` |
| daily 质量 | 空值 0；sample_count<=0 0；合理性范围外每日值 0 | `phase4_verification.txt` |
| 实际回溯 | heart_rate 3 天、sleep_total、ActivitySummary 3 字段、heart_rate 30d 基线重算一致；`VERIFY_OK` | `phase4_verification.txt` |
| 实际 API | `/api/v1/metrics` 200 / total 24；heart_rate 30d series valid 30；vo2max 30d insufficient；baselines 4 窗口 | `metrics_api_actual_check.txt` |
| 版本保留 | `test_rebuild_baselines_keeps_other_algorithm_versions` 通过 | `test_baselines.py` |

---

## 6. 实际数据结果

### 6.1 覆盖和样本

- 24 个指标中 12 个核心指标全部有 daily 行：
  - heart_rate 847 天；resting_heart_rate 813；hrv_sdnn 824；sleep_total 831；steps 1,057；active_energy 1,058；exercise_time 857；workout_count/duration/distance 各 56；vo2max 76；oxygen_saturation 110。
  - 辅助：sleep_core 811、sleep_deep 809、sleep_rem 808、sleep_awake 780、sleep_inbed 708、stand_hours 857、respiratory_rate 823、walking_speed 1,041、environmental_audio 829、headphone_audio 660、wrist_temperature 90、sleeping_breathing_disturbances 39。
- 近 30 天覆盖率（核心）：
  - heart_rate 30/30；resting_heart_rate 30/30；hrv_sdnn 30/30；sleep_total 30/30；steps 30/30；active_energy 30/30；exercise_time 30/30。
  - workout_count 3/30；vo2max 5/30；oxygen_saturation 30/30。
- 说明：workout 指标只在有 workout 的日期存在；不会把“无 workout 记录”推定为确定 0。因此 workout 类 30d/90d/365d 的基线 insufficient 是预期结果。
- 实际 `heart_rate` daily sample_count 300,368 vs 原始 HR 300,582：214 条为 Watch 当日按来源优先规则未进入 daily 的其他来源样本，原始行仍保留。

### 6.2 基线与阈值

- 96 行快照（30/90/365/all × 24 指标）；80 sufficient，16 insufficient。
- 16 条 insufficient 的 `center_value`/`dispersion_*` 都是 null，保留 `valid_day_count`、`sample_count`。
- 稀疏指标实际：
  - VO2Max 30d 5 天、90d 12 天、365d 22 天（均不足）；all 76 天，中心值 47.02。
  - SpO2 30d 30、90d 90、all 110 天可算；365d 110 <180 不足。
  - 睡眠呼吸紊乱 30d 30、all 39 天可算；90d/365d 不足。
  - workout_count/duration/distance 的 30/90/365d 不足；all 56 天可算。
- 基线算法：每日值中位数 + P25/P75；不采用人群均值，不按 sample_count 加权。每日值等权。
- 合理性范围外 daily 值实际为 0；所有 daily 选定值字段无 null；daily sample_count 无 0/负。

### 6.3 实际内容校验

- `phase4_verification.txt`：**VERIFY_OK**。
- 随机 3 天 heart_rate 从原始 Watch-priority 记录重算 mean/sample_count，与 daily 一致。
- sleep_total 2026-12-15 从原始 SleepAnalysis 重算 405.267 min / 15 段，一致。
- 2026-12-15 ActivitySummary 三个字段与 daily 一致。
- heart_rate 30d baseline 重新计算（n=30，median 75.3746，P25 73.7972，P75 77.4361），与 health_baselines 一致。
- 第三次 rebuild 后 daily/baseline 内容哈希与第二次一致：`a7859f...4268`。

---

## 7. G4 闸门逐项

- [x] **每日汇总可以从原始标准化记录复算**：`daily_metrics` 全部由 SQLAlchemy 查询 `health_samples`/`workouts`/`activity_summaries` 得出；CLI `rebuild` 可重算；`verify_phase4.py` 对 heart_rate/sleep/summary/baseline 实际重算通过；测试覆盖 15 条；第三次 rebuild 内容 hash 一致。
- [x] **单位与统计口径有文档说明**：`docs/algorithm/daily-metrics.md`、`baselines.md`；24 指标表、value_field、单位、点/区间规则、缺失处理、阈值；API `GET /metrics` 可读。
- [x] **不同采样频率不会被误当成相同权重**：
  - 点指标每日按来源组选择（Watch/S5+S11 合并优先），不是把 Huawei/iPhone 高频样本简单混入；
  - 步数按值时长摊分 + 每分钟来源优先级；
  - ActivitySummary 优先；
  - 基线用每日一个值等权，sample_count 只记录，不按采样数加权；单测 `test_baseline_uses_daily_values_equally_not_sample_weight` 通过。
- [x] **有效天数和覆盖率可查询**：`GET /series` 的 `calendar_days/valid_days/coverage_ratio/sample_count/sufficient`；`GET /metrics` 的 `valid_days/sample_count/first_date/latest_date`；`coverage_overview.txt` 含 24×5 窗口实际覆盖。
- [x] **缺失数据不被错误填为 0**：daily 只写有观测日；series `points` 缺失日期不出现；测试覆盖 HR 缺日、iPhone InBed-only 不生成 sleep_total；`exercise_time/stand_hours` 的 0 是 summary 真实值；实际 steps all 1057/1298 等显示覆盖。
- [x] **基线计算排除明显无效记录并记录样本量**：`compute_baseline` 排除 null/sample_count<=0/超出合理性范围；`sample_count` 与 `valid_day_count` 写入并 API 返回；实际 daily 无范围外值；`test_baseline_excludes_implausible_values` 通过。
- [x] **稀疏指标不会生成过度确定的趋势结论**：VO2Max/SpO2/腕温/睡眠呼吸紊乱额外最低 20 天；不足时中心/P25/P75 为 null、`sufficient=false`；VO2Max 30/90/365d 实际 insufficient；无 Phase 5 趋势标签；数据库/API 明确返回覆盖与阈值。
- [x] **汇总和基线算法有自动化测试**：64 后端测试通过，其中 Phase 4 新增 15 条；Phase 1–3 回归 49 条通过；前端 5 条回归通过。

**G4 结论：通过，等待用户/主控审核；不进入 Phase 5。**

---

## 8. 已知事项与范围说明

- **基线快照**：Phase 4 保存的 baseline 窗口结束于最新 daily 日期；这是个人的当前历史快照，不是 Phase 5 的当前/参考周期比较。Phase 5 可以用 `compute_baseline(..., end_date=参考期最后一天)` 计算参考期基线。
- **无外部步数 ground truth**：本阶段通过真实数据候选规则对比和来源/区间一致性确定合并方法；没有 Apple Health App 官方日总步数导出作为外部对照。原始多来源步数没被直接相加。
- **Workout 指标**：只在有 workout 的日期写行，未把无记录日期推断为 0。`workout_count`/duration/distance 的基线基于有运动的天数，不应解释为全日期运动概率。
- **baseline 全历史阈值**：`all` 最低 30 个有效天（稀疏额外 20 天）；report 同时暴露 coverage 和 `valid_day_count`，Phase 5 可据此进一步控制结论强度。
- **算法版本管理**：daily rebuild 替换当前 `daily-v1` 行；基线 rebuild 仅替换 `baseline-median-iqr-v1`，其他版本行可保留；`test_rebuild_baselines_keeps_other_algorithm_versions` 通过。`daily_metrics` 表的唯一键不包含 algorithm version，因此当前只保留一个 daily version。
- **未实现**：Phase 5 趋势/评估、标签、方向规则、当前 vs 参考周期、健康评分、AI、HealthKit/iOS、前端指标页。
- 其他：既有 Starlette `httpx` 弃用警告不影响测试；daily/baseline 表结构沿用 Phase 2，无 schema migration。

---

## 9. 方向一致性检查

- 是否以个人历史基线为主：**是**。基线为个人每日值中位数/IQR，不引用人群均值。
- 是否先处理数据质量：**是**。缺失不补零、有效天/覆盖、合理性过滤、source/device 追溯、明确稀疏阈值。
- 是否不生成医学诊断：**是**。仅统计汇总与基线；没有医学标签、AI 文本或健康评分。
- 是否区分事实/算法/AI：**是**。daily/baseline 是确定性算法；AI 未启用。
- 是否保留来源/单位/时间：**是**。raw source/device 保留；daily unit 明确；本地日期口径文档化。
- 是否避免不必要的复杂度：**是**。先用 Python 标准库、简单中位数/IQR；未提前做 Phase 5。
- 是否保护敏感数据：**是**。DB/备份/原始数据均未进入 Git；无第三方请求。
- 是否暂停等待审核：**是**。已停止在 Phase 4，不进入 Phase 5。

---

## 10. 下一阶段建议

- 待审核通过后再进入 Phase 5。
- Phase 5 将基于本阶段 daily/baseline：
  1. 当前周期 vs 参考周期（建议用 `compute_baseline(..., end_date=参考期末)`，可选 7/30/90/365 比较窗口）；
  2. 稳健偏离（中位数/IQR）、趋势斜率/移动平均、连续变化；
  3. 为各指标定义方向；稀疏指标优先检查 `sufficient/valid_day_count/coverage`；
  4. 只描述统计关联，不做诊断；每个 assessment 附 evidence/窗口/规则版本。
- 在审核通过前，不开始 Phase 5。
