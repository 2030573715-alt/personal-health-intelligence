# Phase 3 实施计划：Apple Health 数据导入与清洗

- 阶段：Phase 3
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) 第 4、8 节 Phase 3
- 前置：Phase 0 G0、Phase 1 G1、Phase 2 G2 已通过；Git HEAD `db550a2`
- 状态：计划先行；本计划写入后再实施

## 1. 本阶段目标

1. 实现 Apple Health 目录（实际数据包）与 ZIP/XML 上传两条导入路径。
2. 用 lxml `iterparse` 流式解析 `导出.xml`，导入顶层 `Record`、`Workout`、`ActivitySummary`。
3. 标准化数值/文本、单位、UTC 时间、原始时区偏移、本地日期；保留 source/device 追溯字段。
4. 基于 Phase 2 的 `source_hash` 唯一约束实现幂等重复导入。
5. 用分批事务写入、进度计数、状态更新；失败时自动清理该批次明细并保留 failed 批次记录。
6. 导入后列出实际数量、重复/跳过/失败数量、类型/来源分布与数据质量统计。
7. 为 ECG/GPX/CDA/主 XML 写 `source_assets` 文件级索引；不解析 ECG/GPX 内容为健康样本，不解析 CDA。
8. 用真实数据包完成正式导入与重复导入验证；不进入 Phase 4（不做每日汇总/基线/趋势）。

## 2. 关键数据决策

### 2.1 顶层 Record、嵌套 Record

- 只把 `HealthData` 的直接子 `Record` 写入 `health_samples`。
- `Workout` 内的 `Record` 是 HealthKit 的重复呈现；只计入 `records_skipped_nested`，不写入样本。
- Phase 0 已确认：顶层 Record 1,950,277；物理 `Record` 元素 1,950,280；嵌套 3 条（WorkoutEffortScore）。

### 2.2 source_hash（幂等指纹）

Phase 3 实际扫描确认：若不使用 `creationDate`，有 **43 组同来源/同时间/同值的记录**会被合并；这 43 组在 `creationDate` 上均不同（多数是同一时刻的两个独立样本）。因此：

- Record 指纹包含：
  - `sample_type`、`startDate`、`endDate`、`value`、`unit`
  - `sourceName`、`sourceVersion`
  - 规范化设备字段：`name`、`hardware`、`software`（不含 `0x...` 内存地址）
  - `creationDate`
  - `HKMetadataKeySyncIdentifier`（如存在；同时作为 `source_record_id`）
- Workout 指纹包含活动类型、起止、时长、距离、活动能量、来源/设备、creationDate。
- ActivitySummary 指纹包含日期与所有汇总字段。
- 所有字符串规范化后做 canonical JSON + SHA-256；相同输入得到 64 位 source_hash。
- 预计会保留 **1,950,277 条唯一 Record**（不是 1,950,234）；该结果与 Phase 0 的顶层计数一致。

### 2.3 元数据与 HRV 逐跳

- 每个 Record 的 `MetadataEntry` 全部写入 `metadata_json`（键/值；总数约 169 万条元数据项）；同时写入 `_source_creation_date` 以保留 source 创建时间。
- `HKMetadataKeySyncIdentifier` 写入 `source_record_id`。
- HRV 逐跳 `InstantaneousBeatsPerMinute` **不持久化**；只统计 `hrv_beat_records` / `hrv_beats` 到导入 summary；SDNN 记录本身作为 `health_samples` 正常写入。
- 不把名称/设备地址等身份字段用于 AI；本阶段不调用 AI。

### 2.4 CDA / ECG / GPX

- `export_cda.xml`：不解析为健康样本；作为 `cda_xml` 写入 `source_assets`（文件名、sha256、大小等）。不统计 observation，严格遵守“CDA 首期跳过解析”。
- ECG CSV：不解析为样本；按文件写入 `source_assets`（`asset_type=ecg_csv`，记录数值行数等轻量索引）。
- GPX：不解析为样本；写入 `source_assets`（`asset_type=gpx`，记录 `<trkpt` 点数等轻量索引）。
- 上述所有原始文件保留在用户目录，不复制进仓库。

### 2.5 导入批次与失败处理

- 导入事务采用**分块提交**（默认 chunk size 5000）：每块在一个事务中写入 `health_samples` 并更新批次计数。
- 批次初始 `running`；成功 `completed`；异常 `failed` 并保存错误摘要。
- 失败处理：自动清理该 `import_batch_id` 的 `health_samples/workouts/activity_summaries/source_assets`，保留 failed 批次记录（含计数/错误），避免部分数据被后续查询误用。
- 重复导入：使用 `INSERT ... ON CONFLICT(source_hash) DO NOTHING`；已插入的行不重复，全部计入 `records_skipped_duplicate`。
- 实际第二次导入同一数据包应得到：`records_inserted=0`、`records_skipped_duplicate=1,950,277`、批次仍为 `completed`。

## 3. 实现模块

```text
backend/app/
  importers/
    package_inspector.py       # 目录/ZIP 发现、安全解压、主 XML 定位、附属资产清单
    apple_health_xml.py        # 流式解析器 + 规范化/hash
    import_service.py          # 批次、分块写入、失败清理、导入统计
    cli.py                     # python -m app.importers.cli import <path>
  schemas/
    imports.py                 # ImportBatch output schemas
  api/v1/
    imports.py                 # POST /imports/apple-health, GET /imports, GET /imports/{id}
  repositories/
    (reuse Phase 2; add generic insert-ignore helper if needed)
```

- CLI：
  ```bash
  cd backend
  .venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export
  ```
- API（ZIP/XML 上传）：
  - `POST /api/v1/imports/apple-health`（multipart `file`）→ 202/201 返回 batch。
  - `GET /api/v1/imports` → 批次列表（分页）。
  - `GET /api/v1/imports/{id}` → 批次状态与 summary。
  - ZIP 上传保存到临时目录；安全解压后交给同一条导入管线。
  - API 上传运行在后台任务中；状态通过 import batch 查询。
- 目录路径导入仅通过 CLI/服务器本地管理员入口，不暴露为任意路径 HTTP 参数。

## 4. 安全要求

- ZIP：
  - 拒绝 `..`、绝对路径、符号链接、非普通文件；
  - 限制文件数/总解压大小/压缩比（防 Zip Slip / 压缩炸弹）；
  - 解析前校验主 XML 存在；
  - 原始 ZIP/XML 只读处理；解压到临时目录，导入结束清理。
- 大 XML：流式解析、逐条释放，不构造完整 DOM。
- 不记录原始健康记录/密钥到日志；错误摘要仅记类型/数量/异常消息。
- 不上传/发送任何健康数据到第三方；本阶段不调用 AI。
- 导入前备份数据库（实际导入前使用 Phase 2 备份工具；CLI 说明提供备份命令）。

## 5. 自动化测试计划

- 解析器单元测试：设备字符串解析、时间/时区、数值/分类值、metadata、source_hash（creationDate 区分 43 组重复）、HRV beats 计数。
- 小样本 XML 导入测试（临时 DB）：
  - Record 顶层计数、嵌套跳过、Workout、ActivitySummary、source_assets；
  - 重复导入幂等（inserted=0，skipped_duplicate 合理）；
  - 失败清理（由测试钩子/损坏 XML 触发，batch failed 且无残留明细）；
  - ZIP 安全（正常 ZIP 导入、Zip Slip 拒绝）；
  - API 上传/列表/详情（小 ZIP）；
  - CLI 路径导入。
- 真实数据包正式导入（使用实际 `导出.xml`）：
  - 顶层 records 1,950,277；42 类；65 Workout；857 ActivitySummary；55 source_assets；
  - 重复导入 inserted=0；
  - 用 record count、来源/类型统计与 Phase 0 对照。
- 既有 Phase 1/2 测试全部回归。
- 不以合成数据替代正式验收；小型 XML 仅作单元/边界测试夹具。

## 6. G3 验收对应

- 能成功解析实际数据包；
- 流式解析内存可控；
- 导入前后计数可解释；
- 重复导入不增加记录；
- 失败可恢复、无脏批次；
- 时间/单位/睡眠/HRV 关键类型样本核验；
- 随机抽样记录可回溯到源 XML（source_hash + batch + 源属性）；
- 数据质量报告真实；
- 不支持/不解析类型明确统计（CDA/ECG/GPX nested/HRV beats）。

## 7. 范围外

- 不做每日指标汇总、个人基线、趋势/异常评估（Phase 4–5）。
- 不接入 GLM/AI（Phase 6）。
- 不做前端导入页面/AI 页面（Phase 7）。
- 不做 HealthKit 同步；不写假 Anchor。
- 不修改原始数据包。
