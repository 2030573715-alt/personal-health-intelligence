# 0003 Apple Health 导入设计与 source_hash

- 日期：2026-12-17
- 状态：已接受（Phase 3 基线）

## 决定

1. 目录、ZIP、单 XML 共用一条流式导入管线；实际 1.28 GB 数据包使用 CLI 目录导入，API 仅做 ZIP/XML 上传（同步）。
2. 只导入 HealthData 直接子 Record；嵌套 Record 仅计数不写入。
3. `source_hash` 包含 `creationDate` 与 `HKMetadataKeySyncIdentifier`（如有）。没有 creationDate 时实际数据有 43 组碰撞；包含后 1,950,277 条全部唯一。
4. 所有 `MetadataEntry` 存入 `metadata_json`，并加 `_source_creation_date`；`source_record_id` = sync identifier（如有）。
5. HRV 逐跳不持久化；仅统计数量。SDNN 正常入 `health_samples`。
6. CDA 不解析为样本；ECG/GPX/CDA/主 XML 仅写 `source_assets` 文件级索引。
7. 5000 条/块提交；失败自动清理明细并保留 failed 批次。
8. ZIP 解压做路径穿越/符号链接/大小保护。

## 原因

- 实际扫描确认 43 组同时间/同值/同来源记录在 creationDate 不同；不包含 creationDate 会误合并独立记录。
- 原始数据包含 1,950,277 顶层 Record + 3 嵌套 Record；需要明确区分。
- ZIP 上传和实际本地大包场景不同，分别使用安全解压+同步 API 与 CLI 直接读取。
- Phase 2 的 source_hash 唯一约束提供幂等；重复导入通过 SQLite ON CONFLICT DO NOTHING 实现。
