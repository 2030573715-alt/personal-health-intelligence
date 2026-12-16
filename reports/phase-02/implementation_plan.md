# Phase 2 实施计划：SQLite 数据层与迁移

- 阶段：Phase 2（SQLite 数据层与迁移）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) 第 4、8 节 Phase 2
- 前置：Phase 0 G0、Phase 1 G1 已通过；Git HEAD `676f8f8`
- 状态：计划先行；本计划写入后再实施

## 1. 本阶段目标

1. 设计并实现任务书要求的实体：`health_samples`、`daily_metrics`、`health_baselines`、`health_assessments`、`health_insights`、`import_batches`、`sync_state`。
2. 按已批准的 Phase 0 方案增加：`workouts`、`activity_summaries`、`source_assets`（ECG/GPX/CDA 等附属文件必要索引）。
3. 建立 Alembic 迁移机制，能从空 SQLite 数据库生成完整结构。
4. 建立 SQLAlchemy Session、SQLite WAL/外键、事务边界、连接管理。
5. 实现 Repository/DAO 层，隔离 SQL 细节；覆盖批量写入、幂等/唯一约束、CRUD、关键查询。
6. 实现 SQLite 备份/恢复辅助函数与操作文档。
7. 编写数据模型文档，与实际数据库一致；支持后续 PostgreSQL 迁移（不在本阶段实现 PostgreSQL）。
8. 用自动化测试和真实 SQLite 文件验证 G2；停止等待审核，不开始 Phase 3 导入。

## 2. 设计原则

- 单用户；不引入 `user_id`/多租户字段。
- 所有时间以 UTC 存储；保留原始时区偏移 `original_tz_offset_minutes` 与本地日期 `local_date`。
- 单位标准化字段 + `original_unit` 保留原始单位。
- 每个样本/运动/活动汇总/附属资产都有 `source_hash` 幂等指纹；不同来源的同值记录保留（来源字段进入指纹）。
- 每张明细表都有 `import_batch_id` 外键，来源可追溯到导入批次。
- 不使用 `Record` 是否稳定的内存地址；Phase 3 将用类型、时间、值、来源、规范化设备字段构造 hash。
- 缺失日不写 0；`daily_metrics` 只存有数据的日期；覆盖率由有效日期查询/后续计算。
- 不伪造 HealthKit Anchor：`sync_state` 仅建表和约束，不写任何假 Anchor。
- `health_insights` 只存后端生成的结构化证据与 AI 文本字段，本阶段不调用模型。
- 数据库文件在 `data/phi.db`（忽略），备份目录 `data/backups/`（忽略）。

## 3. 表结构（Phase 2 初始版本）

### 3.1 `import_batches`

- `id` PK
- `source_kind`（directory/zip/xml，nullable）
- `file_name`（仅 basename，nullable）
- `file_sha256`（String 64，nullable，index）
- `file_size_bytes`（BigInteger，nullable）
- `started_at`、`finished_at`
- `status`（pending/running/completed/failed；CheckConstraint）
- `records_seen`、`records_inserted`、`records_skipped_duplicate`、`records_skipped_nested`、`records_unsupported`、`records_failed`
- `workouts_inserted`、`activity_summaries_inserted`
- `error_summary`（Text）
- `summary_json`（JSON）
- `created_at`、`updated_at`

### 3.2 `health_samples`

- `id` PK
- `sample_type`（原始 HealthKit 类型标识，必须保留）
- `value_numeric`、`value_text`（Check：至少一个非空）
- `unit`、`original_unit`
- `start_time_utc`、`end_time_utc`、`original_tz_offset_minutes`、`local_date`
- `source_name`、`source_version`
- `device_name`、`device_hardware`、`device_software`
- `source_record_id`（可空；当前 XML 无稳定 ID）
- `source_hash`（64 位，UNIQUE）
- `metadata_json`
- `import_batch_id` FK → import_batches
- `created_at`
- 索引：`(sample_type, start_time_utc)`、`(local_date, sample_type)`、`import_batch_id`

### 3.3 `workouts`

- `id` PK
- `workout_activity_type`、`start_time_utc`、`end_time_utc`
- `duration_min`、`distance_km`、`active_energy_kcal`、`avg_heart_rate`、`max_heart_rate`
- `source_name`、`source_version`、`device_name`、`device_hardware`、`device_software`
- `source_hash` UNIQUE、`metadata_json`
- `import_batch_id` FK、`created_at`
- 索引：`(workout_activity_type, start_time_utc)`、`import_batch_id`

### 3.4 `activity_summaries`

- `id` PK、`local_date`
- `active_energy_kcal`、`active_energy_goal_kcal`
- `exercise_time_min`、`exercise_goal_min`
- `stand_hours`、`stand_goal_hours`
- `move_time_min`、`move_goal_min`
- `source_hash` UNIQUE、`import_batch_id` FK、`created_at`
- 索引：`local_date`、`import_batch_id`

### 3.5 `source_assets`

用于 ECG CSV / GPX / CDA / 主 XML 等附属资产的**索引**，不存原始内容。

- `id` PK、`asset_type`、`file_name`、`file_sha256`、`file_size_bytes`
- `record_count`（如 ECG 点数 / GPX 轨迹点数）
- `started_at_utc`、`ended_at_utc`
- `metadata_json`
- `import_batch_id` FK、`created_at`
- `file_sha256` UNIQUE（同文件不重复入索引）
- 索引：`asset_type`、`import_batch_id`

### 3.6 `daily_metrics`

- `id` PK、`local_date`、`metric`
- `value_mean`、`value_median`、`value_min`、`value_max`、`value_sum`
- `sample_count`、`unit`
- `algorithm_version`、`computed_at`
- UNIQUE `(local_date, metric)`；索引 `(metric, local_date)`

### 3.7 `health_baselines`

- `id` PK、`metric`
- `window_start`、`window_end`、`window_days`
- `center_value`、`dispersion_low`、`dispersion_high`
- `unit`、`sample_count`、`valid_day_count`
- `algorithm_version`、`computed_at`
- 索引 `(metric, window_end)`；UNIQUE `(metric, window_start, window_end, algorithm_version)`

### 3.8 `health_assessments`

- `id` PK
- `dimension`、`metric`（metric 可空，允许维度级综合评估）
- `period_start`、`period_end`
- `current_period_value`、`reference_period_value`
- `trend_label`（Check：improving/stable/declining/fluctuating/out_of_baseline/insufficient_data）
- `deviation`、`data_sufficiency`
- `rule_version`、`evidence_json`、`created_at`
- 索引 `(dimension, period_end)`、`(metric, period_end)`

### 3.9 `health_insights`

- `id` PK
- `insight_type`、`assessment_id` FK（可空）
- `metric`、`period_start`、`period_end`
- `evidence_json`、`text`、`model_id`、`prompt_version`
- `generated_at`、`status`（draft/success/failed/stale，Check）
- `error_message`、`created_at`
- 索引 `(status, generated_at)`、`(metric, period_end)`、`assessment_id`

### 3.10 `sync_state`

- `id` PK
- `source_type` UNIQUE、`anchor_version`、`anchor_storage_location`
- `last_sync_at`、`status`、`error_summary`
- `created_at`、`updated_at`
- 不写入虚假 HealthKit Anchor。

## 4. 迁移与连接

- Alembic 配置：`backend/alembic.ini`，脚本目录 `app/db/migrations`。
- `app/db/base.py`：`DeclarativeBase` + 命名约定（约束/索引命名）。
- `app/db/session.py`：`create_db_engine(database_url)`、Session factory、`session_scope()`、`get_db()`；
  - SQLite `PRAGMA foreign_keys=ON`；
  - SQLite `PRAGMA journal_mode=WAL`（文件数据库）；
  - `check_same_thread=False`（FastAPI 线程）；
  - pool_pre_ping。
- 初始迁移 `0001_initial_schema.py`：Alembic 自动生成后人工审阅；包含所有表、唯一约束、Check、索引。
- 命令：`cd backend && .venv/bin/alembic upgrade head`；可用 `DATABASE_URL=...` 指向临时数据库。
- 空数据库迁移 → 反射/检查 10 张业务表 + alembic_version；重复 upgrade 幂等；降级仅测试是否可逆（不要求正式保留数据）。

## 5. Repository/DAO

- 通用 `BaseRepository`：`get`、`list`、`add`、`delete`、`flush`。
- `ImportBatchRepository`：创建、按状态/哈希查询、更新状态与计数。
- `HealthSampleRepository`：批量写入、按 source_hash 幂等查询、按类型/日期查询、计数、删除。
- `WorkoutRepository`、`ActivitySummaryRepository`、`SourceAssetRepository`。
- `DailyMetricRepository`：按日期+指标 upsert/查询。
- `HealthBaselineRepository`、`HealthAssessmentRepository`、`HealthInsightRepository`、`SyncStateRepository`。
- 批量写入：`HealthSampleRepository.add_many` 使用 `session.add_all` + flush；另提供 `bulk_insert_ignore_conflicts`（SQLite `ON CONFLICT DO NOTHING`，仅位于 Repository 内，未来 PostgreSQL 只需改这一处）。
- 幂等：`source_hash` UNIQUE；重复写入不产生新行；测试覆盖。
- 事务：`session_scope()` 自动 commit/rollback；异常回滚测试。
- API 层未来只调用 Repository，不写 SQL。

## 6. 备份/恢复

- `app/db/backup.py`：使用 SQLite 在线 backup API 的 `backup_database(database_url, destination)` 与 `restore_database(backup_path, database_url)`，校验 `PRAGMA integrity_check`。
- `docs/data-model/backup-restore.md`：手工 sqlite3 命令、服务停止/重启步骤、WAL 注意事项。
- 测试：写入样本 → 备份 → 删除 → 恢复 → 验证样本恢复；备份完整性检查通过。

## 7. 自动化测试计划（Phase 2）

- `test_migrations.py`：空临时 SQLite 文件执行 Alembic upgrade head，检查 10 张业务表 + alembic_version；重复 upgrade 幂等。
- `test_models.py`：表/列/约束存在；关键索引存在；Check 约束拒绝非法 `trend_label`/状态。
- `test_repositories.py`：CRUD（插入、查询、更新、删除）；各 Repository 关键查询。
- `test_idempotency.py`：相同 source_hash 第二次写入被忽略/拒绝且不计入；重复 batch 不增加行。
- `test_transactions.py`：在事务中插入后抛异常，回滚后行数为 0。
- `test_persistence.py`：关闭 Session/engine 后重新打开同一 SQLite 文件，数据仍存在（服务重启等价验证）。
- `test_backup_restore.py`：备份/恢复往返。
- `test_foreign_keys.py`：无效 import_batch_id 被外键拒绝。
- 既有 Phase 1 测试仍须全部通过。

## 8. 文档与范围

- `docs/data-model/schema.md`：实体、字段、约束、索引、关系、字段口径。
- `docs/data-model/backup-restore.md`：备份恢复操作说明。
- 更新 README：Phase 2 状态、迁移命令、数据库位置。
- 更新 `docs/architecture/phase-2-data-layer.md`：分层与调用流。
- 不实现：Apple Health 解析/导入、日汇总计算、基线/趋势算法、API 业务接口、AI；这些是 Phase 3+。
- 不修改原始 Apple Health 数据；不把数据库提交到 Git。
