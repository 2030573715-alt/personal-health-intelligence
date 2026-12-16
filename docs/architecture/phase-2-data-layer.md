# Phase 2 数据层架构说明

- 阶段：Phase 2（SQLite 数据层与迁移）
- 数据库：SQLite 3.45.3，WAL，外键强制
- ORM：SQLAlchemy 2.1.10；迁移：Alembic 1.20.1
- 运行路径：`backend/`（数据库默认 `../data/phi.db`）

## 1. 分层

```text
FastAPI / 未来 service 层
        │ 只调用 Repository，不写 SQL
        ▼
app/repositories/                 Repository/DAO 层
  base.py                         通用 CRUD
  health_data.py                  samples / workouts / activity / assets
  analytics.py                    daily / baselines / assessments / insights
  imports.py                      import_batches / sync_state
        │
        ▼
app/models/                       SQLAlchemy ORM 模型（10 张业务表）
        │
        ▼
app/db/session.py                 engine / Session / session_scope / get_db
        │  SQLite WAL + foreign_keys=ON
        ▼
data/phi.db                       SQLite 文件（Git 忽略）
```

- `app/db/base.py`：`DeclarativeBase`、约束/索引命名约定。
- `app/db/migrations/`：Alembic 环境、`script.py.mako`、初始迁移 `e44b06870772_initial_schema.py`。
- `app/db/backup.py`：SQLite 在线备份/恢复辅助与 CLI。
- `app/models/`：每张业务表一个模块；`app/models/__init__.py` 统一导出。
- `app/repositories/`：所有数据库访问通过 Repository；API/未来 Service 层不直接写 SQL。

## 2. 数据库连接与事务

`app/db/session.py` 提供：

- `build_engine(database_url)`：创建 engine；SQLite 连接时自动执行：
  - `PRAGMA foreign_keys=ON`
  - `PRAGMA journal_mode=WAL`
  - `PRAGMA synchronous=NORMAL`
  - `check_same_thread=False`（FastAPI 多线程）
- `build_session_factory(engine)`：`Session` 工厂（`autoflush=False`、`expire_on_commit=False`）。
- `get_engine()` / `get_session_factory()` / `get_db()`：应用运行期入口。
- `session_scope(session_factory=None)`：事务上下文，成功 commit，异常 rollback。
- `reset_engine()`：测试/配置重载时清空缓存。

事务边界：

- 导入批次（Phase 3）应在一个 `session_scope` 内完成“批次 + 明细”写入；任一步失败整体回滚。
- API 请求使用 `get_db()` 依赖；由 service 层显式 commit/rollback（Phase 3+）。
- Repository 方法只 `flush()`，不擅自 `commit()`，以便组合成更大事务。

## 3. 幂等与批量写入

- `health_samples.source_hash`、`workouts.source_hash`、`activity_summaries.source_hash` 唯一。
- `source_assets.file_sha256` 唯一。
- `daily_metrics (local_date, metric)` 唯一；`health_baselines (metric, window_start, window_end, algorithm_version)` 唯一。
- `HealthSampleRepository.bulk_insert_ignore_conflicts(rows)`：SQLite `ON CONFLICT(source_hash) DO NOTHING`，重复行不插入；仅位于 Repository 内。
- `HealthSampleRepository.add_many(objects)`：ORM 批量写入，调用方控制事务。
- `DailyMetricRepository.upsert(...)`：按 `(local_date, metric)` 更新/插入。
- 未来迁移 PostgreSQL 时，SQLite 专属的 `on_conflict` 只需在 Repository 边界替换；模型和业务层无需变。

## 4. 数据口径

- 时间：`*_utc` 为 UTC；`local_date` 为 Asia/Shanghai 本地日期；`original_tz_offset_minutes` 保留原偏移。
- 单位：`unit` 标准单位 + `original_unit` 原始单位。
- 缺失：不写入 0 值日期；`daily_metrics` 只包含有数据日期。
- 来源：sourceName/sourceVersion/device_* 保留；设备内存地址不进入指纹。
- `health_samples` 只应存顶层 `Record`（嵌套 Record 不重复写入，Phase 3 执行）。
- `CDA` 不入库；ECG/GPX 只进 `source_assets` 索引，不存原文件内容。
- `sync_state` 只建表，不写虚假 HealthKit Anchor。

## 5. 当前未实现（属于后续阶段）

- Apple XML 解析/导入（Phase 3）。
- `daily_metrics` 计算（Phase 4）。
- 基线、趋势评估、五维状态（Phase 4–5）。
- AI 调用、`health_insights` 写入（Phase 6）。
- API 业务接口（Phase 3+）。
- PostgreSQL 迁移实现（仅为边界预留）。

## 6. 验证

- `backend/tests/test_migrations.py`：空库升级、重复升级、降级后再升级。
- `backend/tests/test_schema_contract.py`：表/列/索引/唯一约束与模型一致。
- `backend/tests/test_repositories.py`：Repository CRUD 与查询。
- `backend/tests/test_idempotency.py`：`source_hash` 幂等。
- `backend/tests/test_transactions.py`：异常回滚/成功提交。
- `backend/tests/test_persistence.py`：关闭并重建 engine 后数据仍在。
- `backend/tests/test_foreign_keys.py`：外键拒绝与删除限制。
- `backend/tests/test_check_constraints.py`：Check 约束。
- `backend/tests/test_backup_restore.py`：备份→删除→恢复。
- `backend/tests/test_session_settings.py`：WAL/外键 PRAGMA。
