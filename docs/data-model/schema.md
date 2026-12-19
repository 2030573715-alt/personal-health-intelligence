# PHI 数据模型（Phase 2 初始版本）

- 数据库：SQLite（WAL、外键强制、Alembic 迁移）
- 迁移版本：`e44b06870772`（initial schema）
- 生成方式：本文表结构由 SQLAlchemy `Base.metadata` / 实际迁移后的 SQLite schema 生成；`alembic check` 无 drift。
- 运行约定：在 `backend/` 下运行；数据库默认位于 `../data/phi.db`（项目 `data/phi.db`），数据库文件不提交 Git。

## 1. 关系与通用约定

- `import_batches 1 ── N health_samples / workouts / activity_summaries / source_assets`：四张明细表通过 `import_batch_id` 外键追溯来源批次；删除有明细的批次被 `RESTRICT` 限制。
- `health_assessments 1 ── N health_insights`：评估被删除时洞察的 `assessment_id` `SET NULL`。
- 时间：所有 `*_utc` 字段存 UTC；`local_date` 存 Asia/Shanghai 本地日期（Phase 3 写入时计算）；`original_tz_offset_minutes` 保留原始时区偏移。
- 单位：`unit` 为标准单位，`original_unit` 保留原始单位。
- 幂等：`health_samples` / `workouts` / `activity_summaries` 的 `source_hash` 唯一；`source_assets.file_sha256` 唯一；`daily_metrics (local_date, metric)` 唯一；`health_baselines (metric, window_start, window_end, algorithm_version)` 唯一。
- 来源：`source_name`、`source_version`、`device_*` 字段保留 Apple Health 来源；设备内存地址不进入指纹。
- 缺失：`daily_metrics` 只写有数据的日期，不把缺失日填 0。
- `health_samples` 的 `value_numeric` 与 `value_text` 至少一个非空；`end_time_utc >= start_time_utc`；`source_hash` 必须为 64 位。
- `health_assessments.trend_label` 只允许 improving / stable / declining / fluctuating / out_of_baseline / insufficient_data。
- `health_insights.status` 只允许 draft / success / failed / stale。
- 不包含 `user_id`/多租户字段（首期单用户）。

## 2. 表结构

### `activity_summaries`

Apple ActivitySummary 每日活动圆环汇总。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `local_date` | `DATE` | 否 |  |
| `active_energy_kcal` | `FLOAT` | 是 |  |
| `active_energy_goal_kcal` | `FLOAT` | 是 |  |
| `exercise_time_min` | `FLOAT` | 是 |  |
| `exercise_goal_min` | `FLOAT` | 是 |  |
| `stand_hours` | `FLOAT` | 是 |  |
| `stand_goal_hours` | `FLOAT` | 是 |  |
| `move_time_min` | `FLOAT` | 是 |  |
| `move_goal_min` | `FLOAT` | 是 |  |
| `source_hash` | `VARCHAR(64)` | 否 | UNIQUE |
| `metadata_json` | `JSON` | 是 |  |
| `import_batch_id` | `INTEGER` | 否 | FK → import_batches.id |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_activity_summaries_source_hash_len`: `length(source_hash) = 64`
- UNIQUE `uq_activity_summaries_source_hash`: source_hash
- INDEX `ix_activity_summaries_import_batch_id`: import_batch_id
- INDEX `ix_activity_summaries_local_date`: local_date

### `daily_metrics`

按本地日期和指标类型汇总的每日指标（Phase 4 写入）。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `local_date` | `DATE` | 否 |  |
| `metric` | `VARCHAR(120)` | 否 |  |
| `value_mean` | `FLOAT` | 是 |  |
| `value_median` | `FLOAT` | 是 |  |
| `value_min` | `FLOAT` | 是 |  |
| `value_max` | `FLOAT` | 是 |  |
| `value_sum` | `FLOAT` | 是 |  |
| `sample_count` | `INTEGER` | 否 | default=0 |
| `unit` | `VARCHAR(50)` | 是 |  |
| `algorithm_version` | `VARCHAR(50)` | 否 | default='v1' |
| `computed_at` | `DATETIME` | 否 | default=utcnow() |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_daily_metrics_sample_count_non_negative`: `sample_count >= 0`
- UNIQUE `uq_daily_metrics_date_metric`: local_date, metric
- INDEX `ix_daily_metrics_metric_local_date`: metric, local_date

### `health_assessments`

趋势/健康评估结果与证据（Phase 5 写入）。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `dimension` | `VARCHAR(60)` | 否 |  |
| `metric` | `VARCHAR(120)` | 是 |  |
| `period_start` | `DATE` | 否 |  |
| `period_end` | `DATE` | 否 |  |
| `current_period_value` | `FLOAT` | 是 |  |
| `reference_period_value` | `FLOAT` | 是 |  |
| `trend_label` | `VARCHAR(30)` | 否 |  |
| `deviation` | `FLOAT` | 是 |  |
| `data_sufficiency` | `VARCHAR(30)` | 否 |  |
| `rule_version` | `VARCHAR(50)` | 否 |  |
| `evidence_json` | `JSON` | 否 |  |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_health_assessments_period_order`: `period_end >= period_start`
- CHECK `ck_health_assessments_trend_label_valid`: `trend_label IN ('improving', 'stable', 'declining', 'fluctuating', 'out_of_baseline', 'insufficient_data')`
- INDEX `ix_health_assessments_dimension_period_end`: dimension, period_end
- INDEX `ix_health_assessments_metric_period_end`: metric, period_end

### `health_baselines`

个人历史基线（Phase 4/5 写入）。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `metric` | `VARCHAR(120)` | 否 |  |
| `window_start` | `DATE` | 否 |  |
| `window_end` | `DATE` | 否 |  |
| `window_days` | `INTEGER` | 否 |  |
| `center_value` | `FLOAT` | 是 |  |
| `dispersion_low` | `FLOAT` | 是 |  |
| `dispersion_high` | `FLOAT` | 是 |  |
| `unit` | `VARCHAR(50)` | 是 |  |
| `sample_count` | `INTEGER` | 否 | default=0 |
| `valid_day_count` | `INTEGER` | 否 | default=0 |
| `algorithm_version` | `VARCHAR(50)` | 否 | default='v1' |
| `computed_at` | `DATETIME` | 否 | default=utcnow() |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_health_baselines_window_days_positive`: `window_days > 0`
- CHECK `ck_health_baselines_window_order`: `window_end >= window_start`
- CHECK `ck_health_baselines_sample_count_non_negative`: `sample_count >= 0`
- CHECK `ck_health_baselines_valid_day_count_non_negative`: `valid_day_count >= 0`
- UNIQUE `uq_health_baselines_metric_window_version`: metric, window_start, window_end, algorithm_version
- INDEX `ix_health_baselines_metric_window_end`: metric, window_end

### `health_insights`

AI 洞察与结构化证据（Phase 6 写入）。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `insight_type` | `VARCHAR(60)` | 否 |  |
| `assessment_id` | `INTEGER` | 是 | FK → health_assessments.id |
| `metric` | `VARCHAR(120)` | 是 |  |
| `period_start` | `DATE` | 是 |  |
| `period_end` | `DATE` | 是 |  |
| `evidence_json` | `JSON` | 否 |  |
| `text` | `TEXT` | 是 |  |
| `model_id` | `VARCHAR(120)` | 是 |  |
| `prompt_version` | `VARCHAR(50)` | 是 |  |
| `generated_at` | `DATETIME` | 是 |  |
| `status` | `VARCHAR(20)` | 否 | default='draft' |
| `error_message` | `TEXT` | 是 |  |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_health_insights_status_valid`: `status IN ('draft', 'success', 'failed', 'stale')`
- INDEX `ix_health_insights_assessment_id`: assessment_id
- INDEX `ix_health_insights_metric_period_end`: metric, period_end
- INDEX `ix_health_insights_status_generated_at`: status, generated_at

### `health_samples`

标准化的健康 Record 样本（顶层 Record 才入此表；嵌套 Record 不重复写入）。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `sample_type` | `VARCHAR(120)` | 否 |  |
| `value_numeric` | `FLOAT` | 是 |  |
| `value_text` | `TEXT` | 是 |  |
| `unit` | `VARCHAR(50)` | 是 |  |
| `original_unit` | `VARCHAR(50)` | 是 |  |
| `start_time_utc` | `DATETIME` | 否 |  |
| `end_time_utc` | `DATETIME` | 否 |  |
| `original_tz_offset_minutes` | `INTEGER` | 是 |  |
| `local_date` | `DATE` | 否 |  |
| `source_name` | `VARCHAR(255)` | 否 |  |
| `source_version` | `VARCHAR(100)` | 是 |  |
| `device_name` | `VARCHAR(255)` | 是 |  |
| `device_hardware` | `VARCHAR(255)` | 是 |  |
| `device_software` | `VARCHAR(100)` | 是 |  |
| `source_record_id` | `VARCHAR(255)` | 是 |  |
| `source_hash` | `VARCHAR(64)` | 否 | UNIQUE |
| `metadata_json` | `JSON` | 是 |  |
| `import_batch_id` | `INTEGER` | 否 | FK → import_batches.id |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_health_samples_source_hash_len`: `length(source_hash) = 64`
- CHECK `ck_health_samples_time_order`: `end_time_utc >= start_time_utc`
- CHECK `ck_health_samples_value_present`: `value_numeric IS NOT NULL OR value_text IS NOT NULL`
- UNIQUE `uq_health_samples_source_hash`: source_hash
- INDEX `ix_health_samples_import_batch_id`: import_batch_id
- INDEX `ix_health_samples_local_date_type`: local_date, sample_type
- INDEX `ix_health_samples_type_start`: sample_type, start_time_utc

### `import_batches`

导入批次与计数；记录每次导入的文件摘要、状态、成功/跳过/失败数量与错误摘要。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `source_kind` | `VARCHAR(20)` | 是 |  |
| `file_name` | `VARCHAR(255)` | 是 |  |
| `file_sha256` | `VARCHAR(64)` | 是 |  |
| `file_size_bytes` | `BIGINT` | 是 |  |
| `started_at` | `DATETIME` | 否 |  |
| `finished_at` | `DATETIME` | 是 |  |
| `status` | `VARCHAR(20)` | 否 | default='pending' |
| `records_seen` | `INTEGER` | 否 | default=0 |
| `records_inserted` | `INTEGER` | 否 | default=0 |
| `records_skipped_duplicate` | `INTEGER` | 否 | default=0 |
| `records_skipped_nested` | `INTEGER` | 否 | default=0 |
| `records_unsupported` | `INTEGER` | 否 | default=0 |
| `records_failed` | `INTEGER` | 否 | default=0 |
| `workouts_inserted` | `INTEGER` | 否 | default=0 |
| `activity_summaries_inserted` | `INTEGER` | 否 | default=0 |
| `error_summary` | `TEXT` | 是 |  |
| `summary_json` | `JSON` | 是 |  |
| `updated_at` | `DATETIME` | 否 | default=utcnow() |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_import_batches_status_valid`: `status IN ('pending', 'running', 'completed', 'failed')`
- INDEX `ix_import_batches_file_sha256`: file_sha256
- INDEX `ix_import_batches_started_at`: started_at
- INDEX `ix_import_batches_status`: status

### `source_assets`

ECG CSV / GPX / CDA / 主 XML 等附属文件的必要索引；不存原始内容。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `asset_type` | `VARCHAR(30)` | 否 |  |
| `file_name` | `VARCHAR(255)` | 否 |  |
| `file_sha256` | `VARCHAR(64)` | 否 | UNIQUE |
| `file_size_bytes` | `BIGINT` | 是 |  |
| `record_count` | `INTEGER` | 是 |  |
| `started_at_utc` | `DATETIME` | 是 |  |
| `ended_at_utc` | `DATETIME` | 是 |  |
| `metadata_json` | `JSON` | 是 |  |
| `import_batch_id` | `INTEGER` | 否 | FK → import_batches.id |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_source_assets_file_sha256_len`: `length(file_sha256) = 64`
- UNIQUE `uq_source_assets_file_sha256`: file_sha256
- INDEX `ix_source_assets_asset_type`: asset_type
- INDEX `ix_source_assets_import_batch_id`: import_batch_id

### `sync_state`

同步状态；为未来 HealthKit Anchor 预留，不写假 Anchor。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `source_type` | `VARCHAR(50)` | 否 | UNIQUE |
| `anchor_version` | `VARCHAR(50)` | 是 |  |
| `anchor_storage_location` | `VARCHAR(500)` | 是 |  |
| `last_sync_at` | `DATETIME` | 是 |  |
| `status` | `VARCHAR(20)` | 否 | default='not_configured' |
| `error_summary` | `TEXT` | 是 |  |
| `updated_at` | `DATETIME` | 否 | default=utcnow() |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- UNIQUE `uq_sync_state_source_type`: source_type

### `workouts`

Workout 运动记录；支持运动次数/时长/距离/心率等运动分析。

| 列 | 类型 | 可空 | 约束/默认 |
|---|---|---:|---|
| `id` | `INTEGER` | 否 | PK |
| `workout_activity_type` | `VARCHAR(120)` | 否 |  |
| `start_time_utc` | `DATETIME` | 否 |  |
| `end_time_utc` | `DATETIME` | 否 |  |
| `duration_min` | `FLOAT` | 是 |  |
| `distance_km` | `FLOAT` | 是 |  |
| `active_energy_kcal` | `FLOAT` | 是 |  |
| `avg_heart_rate` | `FLOAT` | 是 |  |
| `max_heart_rate` | `FLOAT` | 是 |  |
| `source_name` | `VARCHAR(255)` | 否 |  |
| `source_version` | `VARCHAR(100)` | 是 |  |
| `device_name` | `VARCHAR(255)` | 是 |  |
| `device_hardware` | `VARCHAR(255)` | 是 |  |
| `device_software` | `VARCHAR(100)` | 是 |  |
| `source_hash` | `VARCHAR(64)` | 否 | UNIQUE |
| `metadata_json` | `JSON` | 是 |  |
| `import_batch_id` | `INTEGER` | 否 | FK → import_batches.id |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

约束与索引：

- CHECK `ck_workouts_time_order`: `end_time_utc >= start_time_utc`
- CHECK `ck_workouts_source_hash_len`: `length(source_hash) = 64`
- UNIQUE `uq_workouts_source_hash`: source_hash
- INDEX `ix_workouts_import_batch_id`: import_batch_id
- INDEX `ix_workouts_type_start`: workout_activity_type, start_time_utc


### `scoring_rule_versions`

V3.0 新增：版本化评分规则配置（`rules_v3_0.json`）快照。V2 表语义不变。

| 列 | 类型 | 可为空 | 说明 |
|---|---|---|---|
| `id` | `INTEGER` | 否 | PK |
| `rule_version` | `VARCHAR(80)` | 否 | 如 `factor-rules-3.0.0` |
| `algorithm_version` | `VARCHAR(40)` | 否 | 如 `3.0.0` |
| `config_json` | `JSON` | 否 | 当次规则配置快照 |
| `config_path` | `VARCHAR(500)` | 否 | 规则文件路径 |
| `effective_from` | `DATE` | 否 | 生效日期 |
| `change_summary` | `VARCHAR(1000)` | 是 | 变更说明 |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

### `assessment_runs`

V3.0 新增：一次四维评分快照。最新 run 供 V3 API 读取，旧 `rule_version` run 可保留。

| 列 | 类型 | 可为空 | 说明 |
|---|---|---|---|
| `id` | `INTEGER` | 否 | PK |
| `evaluation_date` | `DATE` | 否 | 评估数据截至日 |
| `period_start` | `DATE` | 否 | 当前窗口开始 |
| `period_end` | `DATE` | 否 | 当前窗口结束 |
| `algorithm_version` | `VARCHAR(40)` | 否 | 3.0.0 |
| `rule_version` | `VARCHAR(80)` | 否 | factor-rules-3.0.0 |
| `overall_score` | `FLOAT` | 是 | 0–100；不足时为 NULL |
| `overall_rating` | `VARCHAR(40)` | 是 | 五档中文评级 |
| `valid_dimension_count` | `INTEGER` | 否 | 有效维度数 |
| `valid_dimension_weight` | `FLOAT` | 否 | 有效维度权重和 |
| `status` | `VARCHAR(30)` | 否 | sufficient/partial/insufficient_data |
| `data_coverage` | `FLOAT` | 是 | 有效维度加权数据覆盖 |
| `summary_json` | `JSON` | 否 | 结论、缺失维度、caveats |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

### `dimension_assessments`

V3.0 新增：四维中的一维。

| 列 | 类型 | 可为空 | 说明 |
|---|---|---|---|
| `id` | `INTEGER` | 否 | PK |
| `assessment_run_id` | `INTEGER` | 否 | FK → assessment_runs.id (CASCADE) |
| `dimension_key` | `VARCHAR(40)` | 否 | recovery/exercise/behavior/stress |
| `score` | `FLOAT` | 是 | 0–100；NULL=数据不足 |
| `rating` | `VARCHAR(40)` | 是 | 五档中文评级 |
| `status` | `VARCHAR(30)` | 否 | sufficient/partial/insufficient_data |
| `dimension_weight` | `FLOAT` | 否 | 0.4/0.3/0.2/0.1 |
| `factor_weight_coverage` | `FLOAT` | 否 | 有效参与权重/计划权重 |
| `data_coverage` | `FLOAT` | 否 | 有效因子覆盖率按权重平均 |
| `valid_factor_count` | `INTEGER` | 否 | 有效因子数 |
| `missing_factor_count` | `INTEGER` | 否 | 缺失/未纳入的评分因子数 |
| `explanation_json` | `JSON` | 否 | 摘要、缺失因子、caveats |
| `created_at` | `DATETIME` | 否 | default=utcnow() |

### `factor_assessments`

V3.0 新增：一个因子（含 display_only 与排除原因）。

| 列 | 类型 | 可为空 | 说明 |
|---|---|---|---|
| `id` | `INTEGER` | 否 | PK |
| `assessment_run_id` | `INTEGER` | 否 | FK → assessment_runs.id (CASCADE) |
| `dimension_key` | `VARCHAR(40)` | 否 | 所属维度 |
| `factor_key` | `VARCHAR(80)` | 否 | 配置内唯一 key |
| `score` | `FLOAT` | 是 | 0–10；NULL=不评分 |
| `rating` | `VARCHAR(40)` | 是 | 五档中文评级 |
| `current_value` | `FLOAT` | 是 | 当前 30 天中位/派生值 |
| `unit` | `VARCHAR(40)` | 是 | 单位 |
| `baseline_json` | `JSON` | 否 | 个人基线/派生基线 |
| `anchors_json` | `JSON` | 否 | 评分锚点 |
| `coverage_json` | `JSON` | 否 | 有效天/应有天/覆盖 |
| `included_in_dimension` | `BOOLEAN` | 否 | 是否进入维度分 |
| `exclusion_reason` | `VARCHAR(80)` | 是 | 数据不足/display_only 等 |
| `explanation_code` | `VARCHAR(80)` | 是 | 解释规则 code |
| `rule_version` | `VARCHAR(80)` | 否 | factor-rules-3.0.0 |
| `explanation_json` | `JSON` | 否 | 中文解释/对比/依据 |
| `created_at` | `DATETIME` | 否 | default=utcnow() |


## 3. 不在本阶段实现

- 不导入 Apple Health XML；不产生 `health_samples`/`workouts`/`activity_summaries` 的真实行。
- 不计算 `daily_metrics`、`health_baselines`、`health_assessments`、`health_insights`；表结构已就绪，写入在 Phase 4–6。
- 不调用 GLM；`health_insights.model_id` 等字段留待 Phase 6。
- 不生成 0–100 综合评分；不生成诊断。
- 不实现 HealthKit `sync_state` 的真实同步；不写假 Anchor。

## 4. 迁移与验证

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
```

自动化测试见 `backend/tests/test_migrations.py`、`test_schema_contract.py` 等。

## 5. Phase 3 导入写入约定

- `health_samples` 的 `source_hash` 为 canonical JSON + SHA-256，字段包括 type、start/end、value、unit、sourceName、sourceVersion、规范化设备（name/hardware/software）、creationDate、可选 sync id。
- 为什么包含 creationDate：实际数据中不包含 creationDate 时有 43 组同类型/同值/同时间/同来源的源记录会发生 hash 碰撞；这 43 组的 creationDate 不同。包含后 1,950,277 条顶层 Record 的 hash 全部唯一。
- `metadata_json` 保存全部 Apple `MetadataEntry` 键值，并附加 `_source_creation_date` 保留源创建时间。`source_record_id` 在存在 `HKMetadataKeySyncIdentifier` 时取该值。
- 仅顶层 Record 写入 `health_samples`；Workout 内嵌套 Record 不写入，计入 `records_skipped_nested`（实际数据 3 条）。
- HRV 逐跳 `InstantaneousBeatsPerMinute` 不落库，只在 `import_batches.summary_json` 中计数（4,256 条 HRV 记录 / 234,051 beats）。
- `source_assets` 保存主 XML、CDA、ECG、GPX 的文件级索引；`metadata_json.relative_path` 记录相对路径，`record_count` 记录轻量数量（主 XML 顶层记录数、ECG 数值行数、GPX 点数量；CDA 不解析故为空）。
- `daily_metrics`、`health_baselines`、`health_assessments`、`health_insights` 在 Phase 3 仍为空，后续阶段写入。

## 6. Phase 4 数据写入约定

- `daily_metrics`：每个 `(metric, local_date)` 一行；没有观测的日期**不写行、不补 0**。
  - 点采样指标写 `value_mean/value_median/value_min/value_max`；总量/睡眠/运动指标写 `value_sum`。
  - `sample_count` 为当日使用的原始样本/摘要/睡眠段数（详见 `docs/algorithm/daily-metrics.md`）。
  - `algorithm_version="daily-v1"`；`computed_at` 为重建时间。
- `health_baselines`：每条为某 metric 的一个窗口快照（30/90/365/all）。
  - `center_value`=中位数，`dispersion_low/high`=P25/P75；
  - `sample_count`=采用日的样本数之和，`valid_day_count`=采用的有效天数；
  - `algorithm_version="baseline-median-iqr-v1"`；
  - 有效天不足时保留行与计数，但 `center_value/dispersion_*` 为 null（`sufficient=false`）。
- 没有新增列/表/迁移；Phase 4 只填充 Phase 2 设计的这两张分析表。
- 所有 24 个指标定义见 `docs/algorithm/daily-metrics.md` 与 `GET /api/v1/metrics`。
- 本阶段的 baseline 是快照（end=最新 daily 日期），不是 Phase 5 的当前周期结论。

## 7. Phase 5 趋势评估写入约定

- `health_assessments`：
  - metric 级：`metric` 非空，`dimension` 为五维 code 之一；
  - 维度级：`metric=NULL`，`dimension in (heart, sleep, fitness, activity, vitality)`；
  - 综合级：`metric=NULL`，`dimension="overall"`。
  - 每个当前窗口 30 行（24 metric + 5 dimension + 1 overall）；7/30/90/365 共 120 行。
- `rule_version="trend-v1"`；`period_start/period_end` 为当前周期；`reference_period_value` 为前一等长周期中位数；`deviation` 为相对当前周期前个人基线的 robust z（维/整体为成员最大 |deviation|，仅审计）。
- `current_period_value`：metric 为当前周期中位数；dimension/overall 为 NULL（不同单位不可相加）。
- `data_sufficiency`：metric 为 sufficient/insufficient；维度/整体为 sufficient/partial/insufficient。
- `evidence_json` 含：窗口/参考/基线起止、direction、target、current/reference/baseline 统计、完整当前/参考日值数组、阈值、斜率/移动平均/连续变化、数据不足原因、caveats。
- `health_insights` 仍为空；Phase 5 不调用 AI。未新增表/列/迁移。

## 8. Phase 6 AI 审计写入约定

- 沿用 `health_insights`，不新增表/列/迁移。`health_insights` 现在被 Phase 6 AI 服务用作成功/失败审计：
  - `insight_type`: `weekly_summary` / `metric_trend` / `health_qa`
  - `status`: `success` / `failed`（`draft`/`stale` 仍保留）
  - `metric`, `period_start`, `period_end`, `assessment_id` 关联对应 Phase 5 评估（QA 可空）
  - `text`: 校验通过的结构化回答渲染文本；失败为 NULL
  - `model_id`, `prompt_version`（weekly-summary-v1 / metric-trend-v1 / health-qa-v1）、`generated_at`、`error_message`
- `evidence_json` 保存审计：请求 ID/状态、模型、prompt 版本、允许工具列表、工具调用轨迹（名称/参数/E 编号）、模型所见 E1… 摘要范围、usage、provider request id、latency、结构化回答、validation、QA 的问句 hash/redacted；不保存 API Key/原始 XML/原始健康记录。
- 失败请求：`status='failed'`, `text=NULL`, `error_message` 为用户安全文案；审计仍保留，API 错误 details 含 `audit_insight_id`。
- AI 默认关闭；2026-12-17 用户配置本地 `.env` 后做过 live smoke，`AI_ENABLED=true`、模型 `glm-4.7-flash`、`metric_trend` 真实成功（审计 id 5/6）。`health_insights` 截至 addendum 为 10 行（2 success + 8 failed）。失败审计保留首次 thinking token 上限、1302/1305、grounding 失败记录；详情见 `reports/phase-06/live_validation_addendum.md`。Key 不入库/不入文档。
