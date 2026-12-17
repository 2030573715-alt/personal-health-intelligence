# Apple Health 导入说明（Phase 3）

- 导入器：`backend/app/importers/`
- 入口：
  - CLI：`.venv/bin/python -m app.importers.cli import <dir|zip|xml>`
  - API：`POST /api/v1/imports/apple-health`（multipart `file`，ZIP/XML）
- 当前数据包（实际使用）：`/Users/a1-6/Downloads/apple_health_export/`
- 原始数据只读，不复制、不移动、不修改。

## 1. 支持路径

```bash
cd backend
# 实际 1.28 GB 包：本地目录导入（推荐）
.venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export
```

- CLI 接受目录、ZIP、单个 XML；目录导入会同时索引主 XML、CDA、ECG、GPX。
- API 上传只接受 ZIP/XML，使用同一个导入管线；上传是同步处理（适合较小的 ZIP，1.28 GB 实际包用 CLI）。
- API：`GET /api/v1/imports?limit=20&offset=0`、`GET /api/v1/imports/{id}` 查看批次。

## 2. 数据映射

| XML/文件 | 目标表 | 说明 |
|---|---|---|
| 顶层 `Record` | `health_samples` | 42 类全部保留；`sample_type` 保存原始类型 |
| `Workout` | `workouts` | 65 条；`WorkoutStatistics` 解析距离/能量/心率 |
| `ActivitySummary` | `activity_summaries` | 每日活动圆环汇总 |
| `导出.xml` | `source_assets` | 主 XML 文件级索引（不存内容） |
| `export_cda.xml` | `source_assets` (`cda_xml`) | 跳过解析，只索引文件信息 |
| `electrocardiograms/*.csv` | `source_assets` (`ecg_csv`) | 不解析为样本；记录数值行数 |
| `workout-routes/*.gpx` | `source_assets` (`gpx`) | 不解析为样本；记录 `<trkpt>` 点数 |

嵌套在 `Workout` 内的 `Record` 不写入 `health_samples`，只计入 `records_skipped_nested`。实际数据中 3 条 `WorkoutEffortScore` 属于这种情况（同时以顶层记录存在）。

## 3. 规范化规则

- 时间：源时间（`+0800`）解析为 UTC 存储到 `start_time_utc`/`end_time_utc`；保留 `original_tz_offset_minutes`；`local_date` 取源时间当地的日期。
- 单位：`unit`/`original_unit` 保留源单位；每个记录按原单位存储（Phase 4 再做标准单位换算）。
- 值：数值写 `value_numeric`；分类/文本值写 `value_text`；至少一个非空。
- 设备：解析 `name`、`hardware`、`software`（完整保留 `Watch5,2` 与 `Watch7,18` 这样的逗号）；设备内存地址不进入 source_hash。
- 来源：`source_name`、`source_version` 原样保留；`source_record_id` 取 `HKMetadataKeySyncIdentifier`（如有）。
- metadata：所有 `MetadataEntry` 键/值存入 `metadata_json`，另加 `_source_creation_date` 保留源 `creationDate`。

## 4. source_hash（幂等指纹）

实现：`app/importers/apple_health_xml.py` 的 `record_source_hash()`。

Record 的 canonical JSON 包含：

- `type`、`startDate`、`endDate`、`value`、`unit`
- `sourceName`、`sourceVersion`
- 规范化设备：`name`、`hardware`、`software`
- `creationDate`
- `HKMetadataKeySyncIdentifier`（如有）

使用 `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False)` 后 SHA-256。

> 为什么包含 `creationDate`：实际扫描显示，如果不含 creationDate，1,950,277 条顶层记录中有 43 条会与另一条同类型/同值/同时间/同来源的记录冲突；这 43 组的 creationDate 不同。包含 creationDate 后 1,950,277 条 source_hash 全部唯一。这符合“不能简单按时间+值删除记录”的要求。

- Workout：活动类型、起止、时长、距离、能量、平均/最大心率、来源/设备、creationDate。
- ActivitySummary：日期 + 全部汇总字段。
- `source_hash` 唯一约束在数据库中；重复导入通过 SQLite `ON CONFLICT DO NOTHING` 跳过。

## 5. 批次与失败处理

`import_batches` 字段口径：

- `records_seen`：顶层 `Record` 元素数量（不包含嵌套重复 Record）。
- `records_inserted`：实际插入 `health_samples` 的数量。
- `records_skipped_duplicate`：因 `source_hash` 已存在而跳过的数量。
- `records_skipped_nested`：Workout 内嵌套 Record 的数量。
- `records_failed`：无法标准化的顶层 Record 数量。
- `records_unsupported`：未支持顶层元素数量（当前数据 0；所有 Record 类型都保留）。
- `workouts_inserted`、`activity_summaries_inserted`：实际插入的运动/活动汇总数量。
- `summary_json`：类型/来源分布、HRV 逐跳计数、资产计数、导出元数据等。

导入流程：

1. 准备输入（目录 / 安全解压 ZIP / 单 XML）。
2. 在 `import_batches` 创建 `running` 批次。
3. lxml `iterparse` 流式解析；每 **5000** 条 Record 事务提交一次，同时更新批次计数（进度）。
4. 写入 Workout、ActivitySummary、source_assets（幂等 upsert）。
5. 完成时写 `summary_json`、状态 `completed`、结束时间。

失败时：

- 回滚当前事务；
- 自动删除该批次的 `health_samples`、`workouts`、`activity_summaries`、`source_assets`；
- 把批次标记为 `failed`、记录 `error_summary`；批次行保留用于审计，不留下可用于分析的半成品行；
- 可重新导入（新批次）。

## 6. ZIP 安全

- 拒绝绝对路径、`..`、反斜杠路径、符号链接、重复成员名；
- 控制成员数（10,000）与总解压大小（8 GiB）；
- 解压到临时目录，导入结束清理；
- 原始 ZIP 不写入数据库；`source_assets` 只存文件级元数据。

## 7. 当前阶段未做

- 每日指标、基线、趋势、异常评估（Phase 4–5）。
- ECG/GPX 波形/轨迹解析（仅索引）。
- CDA observation 解析（仅索引）。
- AI 调用/健康结论（Phase 6）。
- 前端导入页面（Phase 7）。
