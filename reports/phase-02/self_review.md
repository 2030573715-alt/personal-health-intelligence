# Phase 02 自审核报告

- 阶段：Phase 2（SQLite 数据层与迁移）
- 完成时间：2026-12-17 01:40（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) 第 4、8 节 Phase 2
- 实施计划：[implementation_plan.md](implementation_plan.md)
- 前置提交：`a46cdeb`（Phase 0 基线）、`676f8f8`（Phase 1）
- 阶段状态：**Phase 2 完成，G2 自检通过；停在此处等待审核，未进入 Phase 3**

---

## 1. 本阶段目标

- 目标：
  1. 设计并实现任务书要求的 SQLite 数据表。
  2. 建立 Alembic 迁移机制，空库可由迁移完整创建。
  3. 建立索引、唯一/幂等约束、Check 约束与外键。
  4. 实现 Repository/DAO，实现事务、批量写入、查询、幂等。
  5. 实现 SQLite 备份/恢复辅助与操作文档。
  6. 写数据模型文档，保证与数据库一致。
- 实际完成：
  - 实现 10 张业务表（任务书 7 类 + `workouts`、`activity_summaries`、`source_assets`）。
  - 实现 SQLAlchemy 2.1.10 模型、SQLite WAL/外键 session、10 个 Repository 类。
  - 实现 1 个 Alembic 初始迁移 `e44b06870772`。
  - 实现 SQLite 在线备份/恢复函数及 CLI。
  - 新增 Phase 2 测试 24 条（总后端测试 32 条，含 Phase 1 8 条）；全部通过。
  - 实际在默认 `data/phi.db` 执行迁移；10 张表为空，WAL / 外键生效。
  - 写数据模型、备份恢复、数据层架构和数据库决策文档。
  - **没有**实现 Apple Health 导入（Phase 3）、每日指标计算（Phase 4）、趋势评估、AI 或业务 API。

---

## 2. 依赖版本

### 2.1 后端

| 项目 | 版本 |
|---|---|
| Python | 3.12.7（`backend/.venv`） |
| SQLAlchemy | 2.1.10 |
| Alembic | 1.20.1 |
| SQLite | 3.45.3 |
| Pydantic | 2.14.4 |
| pydantic-settings | 2.16.4 |
| pytest | 9.2.0 |
| httpx | 0.29.0 |
| FastAPI | 0.168.1（Phase 1 未变） |

- **Phase 2 没有新增第三方依赖**；SQLAlchemy/Alembic 已在 Phase 1 的 `requirements.txt` 中。
- `backend/.venv/bin/pip check` → `No broken requirements found.`
- `requirements.txt`、`requirements-dev.txt`、`requirements.lock.txt` 未修改。
- 前端依赖未修改；回归 `pnpm test` 5 passed。

---

## 3. 变更文件清单

### 3.1 根目录与文档

| 文件 | 变更 | 类型 |
|---|---|---|
| `.gitignore` | 增加 `data/backups/`、`*.db-journal` 忽略规则 | 修改 |
| `README.md` | 更新 Phase 2 状态、迁移命令、数据层说明、文档链接 | 修改 |
| `docs/architecture/phase-1-skeleton.md` | 标记为历史文档并链接 Phase 2 数据层 | 修改 |
| `docs/architecture/phase-2-data-layer.md` | 分层、连接/事务、幂等、范围 | 新增 |
| `docs/data-model/schema.md` | 10 张表逐列、约束、索引、口径 | 新增 |
| `docs/data-model/backup-restore.md` | SQLite 备份/恢复与验证说明 | 新增 |
| `docs/decisions/0002-database-schema.md` | 数据库与幂等模型决策 | 新增 |
| `data/phi.db` | 本地迁移后数据库（0 行，Git 忽略） | 新增（不提交） |
| `reports/phase-02/implementation_plan.md` | Phase 2 实施计划 | 新增 |
| `reports/phase-02/self_review.md` | 本报告 | 新增 |

### 3.2 数据库与迁移

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/alembic.ini` | Alembic 配置；默认 SQLite URL | 新增 |
| `backend/app/db/base.py` | Declarative Base、命名约定 | 新增 |
| `backend/app/db/session.py` | engine、Session、WAL、外键、`session_scope`、`get_db` | 新增 |
| `backend/app/db/backup.py` | SQLite 在线 backup/restore 与 CLI | 新增 |
| `backend/app/db/migrations/env.py` | Alembic 环境，支持 `-x db_url`、配置 attribute | 新增 |
| `backend/app/db/migrations/script.py.mako` | Alembic 模板 | 新增 |
| `backend/app/db/migrations/README` | Alembic 迁移说明 | 新增 |
| `backend/app/db/migrations/versions/e44b06870772_initial_schema.py` | 初始 schema 迁移（10 表、索引、约束、外键） | 新增 |

### 3.3 模型与 Repository

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/app/models/__init__.py` | 统一导出 10 个模型 | 修改 |
| `backend/app/models/mixins.py` | `created_at`/`updated_at` 与 `utcnow` | 新增 |
| `backend/app/models/import_batch.py` | `import_batches` | 新增 |
| `backend/app/models/health_sample.py` | `health_samples` | 新增 |
| `backend/app/models/workout.py` | `workouts` | 新增 |
| `backend/app/models/activity_summary.py` | `activity_summaries` | 新增 |
| `backend/app/models/source_asset.py` | `source_assets`（ECG/GPX/CDA/XML 索引） | 新增 |
| `backend/app/models/daily_metric.py` | `daily_metrics` | 新增 |
| `backend/app/models/health_baseline.py` | `health_baselines` | 新增 |
| `backend/app/models/health_assessment.py` | `health_assessments` | 新增 |
| `backend/app/models/health_insight.py` | `health_insights` | 新增 |
| `backend/app/models/sync_state.py` | `sync_state`（不写假 Anchor） | 新增 |
| `backend/app/repositories/__init__.py` | 导出 Repository | 修改 |
| `backend/app/repositories/base.py` | 通用 CRUD Repository | 新增 |
| `backend/app/repositories/health_data.py` | `HealthSampleRepository`、`WorkoutRepository`、`ActivitySummaryRepository`、`SourceAssetRepository`；批量写入/幂等 upsert | 新增 |
| `backend/app/repositories/analytics.py` | `DailyMetricRepository`、`HealthBaselineRepository`、`HealthAssessmentRepository`、`HealthInsightRepository` | 新增 |
| `backend/app/repositories/imports.py` | `ImportBatchRepository`、`SyncStateRepository` | 新增 |

### 3.4 测试

| 文件 | 测试数 | 类型 |
|---|---:|---|
| `backend/tests/conftest.py` | shared fixtures | 修改 |
| `backend/tests/__init__.py` | 包标记 | 新增 |
| `backend/tests/helpers.py` | Alembic 测试配置/升级/降级、hash 工具 | 新增 |
| `backend/tests/factories.py` | 数据库测试对象工厂 | 新增 |
| `backend/tests/test_migrations.py` | 3 | 新增 |
| `backend/tests/test_schema_contract.py` | 3 | 新增 |
| `backend/tests/test_session_settings.py` | 1 | 新增 |
| `backend/tests/test_repositories.py` | 6 | 新增 |
| `backend/tests/test_idempotency.py` | 2 | 新增 |
| `backend/tests/test_transactions.py` | 2 | 新增 |
| `backend/tests/test_persistence.py` | 1 | 新增 |
| `backend/tests/test_foreign_keys.py` | 2 | 新增 |
| `backend/tests/test_check_constraints.py` | 3 | 新增 |
| `backend/tests/test_backup_restore.py` | 1 | 新增 |
| `backend/tests/test_system.py`、`test_errors.py`、`test_config.py` | 8（Phase 1 原有） | 未修改 |

### 3.5 证据文件

`reports/phase-02/` 下：`implementation_plan.md`、`self_review.md`、`pytest_phase2.txt`、`alembic_autogenerate.txt`、`alembic_upgrade.txt`、`alembic_current.txt`、`alembic_check.txt`、`alembic_history.txt`、`default_db_verification.txt`、`restart_persistence_check.txt`、`compileall.txt`、`pip_check.txt`、`frontend_regression.txt`、`final_verification.txt`、`git_hygiene_check.txt`。

---

## 4. 实际执行命令

关键命令（均为真实执行）：

```bash
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence/backend

# Alembic 初始化与初始迁移
.venv/bin/alembic init app/db/migrations
.venv/bin/alembic revision --autogenerate -m "initial schema"
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
.venv/bin/alembic history

# 模型/Repository 导入与默认 DB 连接检查
.venv/bin/python - <<'PY'
from app.db.base import Base
import app.models
print(sorted(Base.metadata.tables))
# get_engine() 连接后检查 PRAGMA journal_mode / foreign_keys
PY

# Phase 2 测试（含 Phase 1 回归）
.venv/bin/pytest
.venv/bin/python -m compileall -q app tests
.venv/bin/pip check

# 独立进程持久化验证（临时 SQLite 文件）
# 进程 1：升级 DB → 写批次 + 样本 → commit；
# 进程 2：重新创建 engine/session → 读到 samples=1、found=True
.venv/bin/python - "$URL" ...   # 进程 1 写入
.venv/bin/python - "$URL" ...   # 进程 2 读取

# 默认库核验
.venv/bin/python - <<'PY'
from app.db.session import build_engine, get_settings
from sqlalchemy import inspect, text
engine = build_engine(get_settings().database_url)
print(sorted(inspect(engine).get_table_names()))
# session 连接后：journal_mode=wal, foreign_keys=1
# 10 张业务表逐表 count(*) = 0
PY

# 前端回归（未改动前端）
cd ../frontend && pnpm test
```

> `alembic revision --autogenerate` 生成的迁移文件为 `backend/app/db/migrations/versions/e44b06870772_initial_schema.py`；已人工审阅，`alembic check` 确认无 drift。

---

## 5. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| 后端 pytest（Phase 1 + 2） | **32 passed**，1 个既有 Starlette TestClient 弃用警告 | `pytest_phase2.txt` |
| 空库 Alembic upgrade | 通过：10 张业务表 + `alembic_version` | `test_migrations.py` / `default_db_verification.txt` |
| 重复 upgrade | 通过（幂等，无错误） | `test_repeated_upgrade_is_idempotent` |
| downgrade base + 再次 upgrade | 通过 | `test_downgrade_base_and_upgrade_again` |
| 表/列/索引/唯一约束与模型一致 | 通过 | `test_schema_contract.py` |
| 数据模型文档与模型一致 | 通过（逐表逐列 + 索引检查） | `test_schema_doc_lists_every_table_and_column` |
| Repository CRUD | 通过 | `test_repositories.py` |
| `source_hash` 幂等（批量忽略重复） | 通过 | `test_idempotency.py` |
| 事务异常回滚 | 通过 | `test_transactions.py` |
| 重启/重建 engine 后数据仍在 | 通过 | `test_persistence.py` |
| 独立进程读取持久化数据 | 通过：`process_1_written samples=1 batches=1`；`process_2_read samples=1 found=True` | `restart_persistence_check.txt` |
| 外键拒绝 / 批次删除受限 | 通过 | `test_foreign_keys.py` |
| Check 约束（状态、趋势标签、value 必须存在） | 通过 | `test_check_constraints.py` |
| SQLite WAL + foreign_keys | 通过：`journal_mode=wal`、`foreign_keys=1` | `test_session_settings.py` / `default_db_verification.txt` |
| SQLite 备份 → 删除 → 恢复 | 通过 | `test_backup_restore.py` |
| `alembic check` | 通过：`No new upgrade operations detected.` | `alembic_check.txt` |
| `pip check` | 通过：`No broken requirements found.` | `pip_check.txt` |
| `compileall` | 通过 | `compileall.txt` |
| 前端回归 `pnpm test` | 5 passed（与 Phase 1 相同） | `frontend_regression.txt` |

---

## 6. 数据库与迁移验证

- 默认数据库：`data/phi.db`（`sqlite:///../data/phi.db`，相对 `backend/`）。
- 迁移 head：`e44b06870772`。
- 默认库 business tables：**10** 张；全部表行数 **0**（无健康数据导入）。
- 实际 `PRAGMA journal_mode` = `wal`；`PRAGMA foreign_keys` = `1`。
- 外键：`health_samples/workouts/activity_summaries/source_assets → import_batches`（`RESTRICT`）；`health_insights.assessment_id → health_assessments`（`SET NULL`）。
- 唯一约束：`health_samples.source_hash`、`workouts.source_hash`、`activity_summaries.source_hash`、`source_assets.file_sha256`、`daily_metrics(local_date, metric)`、`health_baselines(metric, window_start, window_end, algorithm_version)`、`sync_state.source_type`。
- 索引：`health_samples(sample_type,start_time_utc)`、`(local_date,sample_type)`、`import_batch_id`；`daily_metrics(metric,local_date)`；`workouts(type,start)`；`activity_summaries(local_date)`；`health_assessments(dimension,period_end)` / `(metric,period_end)`；`health_insights(status,generated_at)` / `(metric,period_end)` 等。
- 默认库的 `alembic_version` 已存在；`data/phi.db` 被 `.gitignore` 忽略，不提交。

---

## 7. 验收闸门逐项检查（G2）

- [x] **空数据库可通过迁移完整创建**：`test_upgrade_head_creates_schema_from_empty_db` 通过；默认库已实际 upgrade。
- [x] **重启服务后数据仍存在**：`test_data_survives_engine_restart` 通过；独立两进程写入/读取 `restart_persistence_check.txt` 通过；`process_2_read samples=1 found=True`。
- [x] **可插入、查询、更新和删除测试数据**：`test_repositories.py` 覆盖 ImportBatch、HealthSample、Workout、ActivitySummary、SourceAsset、DailyMetric、Baseline、Assessment、Insight、SyncState。
- [x] **唯一性/幂等约束测试通过**：`test_idempotency.py`；`HealthSampleRepository.bulk_insert_ignore_conflicts` 第二次返回 0；ORM 唯一约束抛 `IntegrityError` 并 rollback。
- [x] **事务失败可回滚**：`test_session_scope_rolls_back_on_exception` 通过（rollback 后 batch/sample 均为 0）；成功提交测试通过。
- [x] **关键查询有合理索引**：`test_schema_contract.py` 校验所有显式索引和唯一约束；`health_samples` 查询索引列顺序被单独断言。
- [x] **Repository 层隔离 SQL 细节**：所有数据库读写通过 `app/repositories/` 的 Repository 类；SQLite 专属 `ON CONFLICT` 仅存在于 `HealthSampleRepository` / `DailyMetricRepository`；数据层模型/文档见 `docs/architecture/phase-2-data-layer.md`。
- [x] **数据模型文档与实际数据库一致**：`docs/data-model/schema.md` 由 SQLAlchemy metadata 生成；`test_schema_doc_lists_every_table_and_column` 校验表/列/索引覆盖；`test_schema_contract.py` 校验实际数据库与模型一致；`alembic check` 无 drift。

**G2 结论：通过，等待用户/主控审核；不进入 Phase 3。**

---

## 8. 已知事项与范围说明

- **没有新依赖**：SQLAlchemy/Alembic 已在 Phase 1 安装；未安装 PostgreSQL 驱动或 AI SDK。
- **`created_at`/`updated_at`/`algorithm_version` 等默认值在 SQLAlchemy Python 侧**，不是数据库 server default；通过 ORM/Repository 插入时自动生效，纯原始 SQL 插入需显式提供。这是 Phase 2 的已知实现选择，未影响测试。
- **`data/phi.db` 当前有 10 张表但 0 行**；这是本地迁移库。真实导入在 Phase 3。
- **`source_assets` 表为空**；ECG/GPX/CDA 文件索引将在 Phase 3 导入时写入（只存文件级元数据，不存原始内容）。
- **`health_samples` 的 `source_hash` 生成逻辑**在 Phase 3 实现；本阶段只提供唯一约束和 Repository 幂等写入。
- **`daily_metrics`、`health_baselines`、`health_assessments`、`health_insights`** 都为空；表结构已就绪，计算/写入是 Phase 4–6。
- **既有警告**：Starlette TestClient 的 `httpx` 弃用提示（Phase 1 已有），不影响测试；未引入新的测试失败。
- **未实现**：Apple Health XML 解析/导入、CLI 目录导入、ZIP 上传、每日汇总、趋势、AI、业务 API、HealthKit、PostgreSQL 迁移。没有开始 Phase 3。
- 未修改原始 Apple Health 数据；没有把任何健康数据、数据库、`.env`、虚拟环境、`node_modules` 或密钥提交到 Git。

---

## 9. 方向一致性检查

- 是否符合产品定位：**是**。单用户个人健康数据层；无多租户/SaaS/医疗器械化。
- 是否优先个人历史基线：**是**。`health_baselines` 及算法版本/有效天数/样本量字段已预留；未用通用人群均值。
- 是否区分数据事实、算法判断、AI 解释：**是**。样本/指标/评估/洞察分表和分阶段；AI 未接入。
- 是否保留来源、单位、时间与覆盖率：**是**。source/device、unit/original_unit、UTC/local_date/tz offset、sample_count 与算法版本字段保留。
- 是否保留未来 HealthKit/iOS 接入：**是**。API 方向未改变；`sync_state` 预留但未写假 Anchor。
- 是否避免不必要复杂度：**是**。没有实现导入/API/算法/AI；只加数据库层与必要的小表。
- 是否保护敏感健康数据：**是**。数据库、备份、原始数据均 Git 忽略；备份文档；没有数据导入。
- 是否存在没有真实实现却展示的功能：**否**。没有新的 UI 功能；前端未改。
- 是否存在无法追溯到数据的健康结论：**否**。本阶段没有生成任何健康结论。
- 本阶段是否应暂停等待审核：**是**。已停止在 Phase 2，不进入 Phase 3。

---

## 10. 下一阶段建议

- 是否建议进入 Phase 3：**是，但需用户/主控审核通过后再进入**。
- Phase 3 前置条件：
  1. 审核 Phase 2 模型、迁移、Repository 与测试结果。
  2. 确认 Phase 3 的 CLI 本地目录导入（实际 1.28GB 包优先）与 ZIP 上传双路径。
  3. 确认 `source_hash` 构造规则（Phase 3 实现）和 `source_assets` 的写入范围（ECG/GPX/CDA 仅索引）。
  4. 保持不把原始 XML/GPS/ECG/逐跳 BPM 发送给 AI。
- Phase 3 启动后第一步：流式解析真实 `导出.xml`，核对顶层 Record 1,950,277 / 42 类 / 65 Workout / 857 ActivitySummary；导入前先备份数据库；完成后生成 `reports/phase-03/self_review.md` 并停在 G3。
