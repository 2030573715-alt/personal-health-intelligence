# 0002 数据库与幂等模型

- 日期：2026-12-17
- 状态：已接受（Phase 2 基线）

## 决定

1. Python 使用 SQLAlchemy 2.1.10 + Alembic 1.20.1；本地数据库 SQLite，WAL 模式，连接时开启 `foreign_keys=ON`。
2. 建模任务书七类实体，并按 Phase 0 已批准方案增加：
   - `workouts`：运动明细（运动次数/时长/距离/心率）。
   - `activity_summaries`：Apple 每日活动圆环汇总。
   - `source_assets`：ECG/GPX/CDA/主 XML 的文件级索引（不存原文件内容）。
3. 每个来源明细（样本/运动/活动汇总/资产）保留 `import_batch_id` 外键与来源字段。
4. 幂等使用 `source_hash`/`file_sha256` 唯一约束；不使用 `Record` 内存地址；不把不同来源的同值记录合并。
5. 时间存 UTC，同时保留 `original_tz_offset_minutes` 与 `local_date`；单位同时保留标准单位与原始单位。
6. `daily_metrics` 只写有数据的日期，不填 0；`health_assessments.trend_label` 限定为任务书六种标签。
7. `sync_state` 为未来 HealthKit 预留，不写假 Anchor。
8. 不生成 0–100 综合评分，不生成诊断；AI 字段只在 Phase 6 使用。
9. 所有数据库访问通过 Repository/DAO 层；Repository 只 `flush`，由外层 `session_scope`/service 控制 commit/rollback。

## 不采用

- 不在 Phase 2 实现数据导入、每日计算、趋势、AI 或业务 API。
- 不引入多租户/用户表。
- 不把原始 XML、ECG、GPX 存入数据库。
- 不在本阶段实现 PostgreSQL 或分布式事务。

## 后果

- Phase 3 可直接使用上述模型和 Repository 进行流式导入。
- 未来 PostgreSQL 迁移只需替换 engine URL 和 Repository 中的 SQLite 专属 upsert；模型/服务层保持。
