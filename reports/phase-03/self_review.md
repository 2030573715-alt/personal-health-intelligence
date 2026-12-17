# Phase 03 自审核报告

- 阶段：Phase 3（Apple Health 数据导入与清洗）
- 完成时间：2026-12-17（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) 第 8 节 Phase 3
- 实施计划：[implementation_plan.md](implementation_plan.md)
- 导入与质量报告：[import_report.md](import_report.md)
- 前置提交：`a46cdeb`（Phase 0）、`676f8f8`（Phase 1）、`db550a2`（Phase 2）
- 阶段状态：**Phase 3 完成，G3 自检通过；停在此处等待审核，未进入 Phase 4**

---

## 1. 本阶段目标

- 目标：
  1. 实际 Apple Health 数据包（目录）导入；ZIP/XML 上传路径。
  2. 流式 XML 解析、字段标准化、来源追溯、去重/幂等。
  3. 失败可恢复、无脏批次；不修改原始数据。
  4. 输出可解释的批次统计与数据质量报告。
  5. CDA 跳过解析但保留；ECG/GPX 仅做文件索引；HRV 逐跳不落库。
- 实际完成：
  - 实现 `app/importers/`：包检查/安全 ZIP、流式 XML 解析、hash、导入服务、CLI。
  - 实现 `POST /api/v1/imports/apple-health`、`GET /api/v1/imports`、`GET /api/v1/imports/{id}`。
  - 对实际 `导出.xml` 正式导入：**1,950,277 条 `health_samples`、65 条 Workout、857 条 ActivitySummary、55 条 source_assets**。
  - 同一数据包重复导入：**新增 0 条**，1,950,277 条全部跳过为重复；Workout/ActivitySummary/source_assets 同样全部跳过。
  - 新增 Phase 3 测试 17 条；后端总测试 **49 条全部通过**，Phase 1/2 回归通过。
  - 数据质量报告、source_hash 碰撞检查、随机样本回溯、API 实际库查询均完成。
  - **未开始 Phase 4**：没有做每日汇总、基线、趋势、异常评估或 AI。

---

## 2. 依赖版本

| 项目 | 版本 |
|---|---|
| Python | 3.12.7（`backend/.venv`） |
| lxml（Phase 3 新增） | **6.2.1** |
| SQLAlchemy | 2.1.10 |
| Alembic | 1.20.1 |
| SQLite | 3.45.3 |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 |
| pytest | 9.2.0 |
| httpx | 0.29.0 |
| FastAPI | 0.168.1 |

- `requirements.txt` 新增 `lxml==6.2.1`；`requirements.lock.txt` 已用 `pip freeze` 更新。
- 未安装 `zhipuai` 或 PostgreSQL 驱动；AI 仍未配置。
- `backend/.venv/bin/pip check` → `No broken requirements found.`
- 前端依赖未变；`pnpm test` 回归 5 passed。

---

## 3. 变更文件清单

### 3.1 导入器与 API

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/app/importers/package_inspector.py` | 目录/ZIP/XML 准备、ZIP 安全解压、主 XML/附属文件发现、资产 hash/record_count | 新增 |
| `backend/app/importers/apple_health_xml.py` | lxml iterparse、Record/Workout/ActivitySummary 解析、设备/metadata、source_hash、HRV beat 计数 | 新增 |
| `backend/app/importers/import_service.py` | 批次、分块事务提交、进度、幂等、失败清理、summary | 新增 |
| `backend/app/importers/cli.py` | `python -m app.importers.cli import <path>` | 新增 |
| `backend/app/importers/__init__.py` | 导出导入接口 | 修改 |
| `backend/app/api/v1/imports.py` | 上传/列表/详情 API | 新增 |
| `backend/app/api/v1/router.py` | 挂载 imports 路由 | 修改 |
| `backend/app/schemas/imports.py` | ImportBatchOut / ImportBatchList | 新增 |
| `backend/app/repositories/base.py` | 增加通用的 SQLite `insert_ignore_conflicts` | 修改 |

### 3.2 配置/依赖/文档

| 文件 | 变更 | 类型 |
|---|---|---|
| `backend/requirements.txt` | 增加 `lxml==6.2.1` | 修改 |
| `backend/requirements.lock.txt` | `pip freeze` 更新（lxml 6.2.1） | 修改 |
| `docs/import/apple-health.md` | 导入映射、source_hash、批次口径、失败处理、ZIP 安全 | 新增 |
| `docs/decisions/0003-import-design.md` | 导入设计决策 | 新增 |
| `docs/data-model/schema.md` | 追加 Phase 3 写入约定、metadata/source_hash 说明 | 修改 |
| `README.md` | Phase 3 状态、实际导入结果、CLI/API 用法、文档链接 | 修改 |

### 3.3 测试

| 文件 | 新增测试 | 类型 |
|---|---:|---|
| `backend/tests/conftest.py` | api_client fixture + 依赖覆盖 | 修改 |
| `backend/tests/import_fixtures.py` | 真实结构的小型 Apple Health 夹具（XML/ECG/GPX/CDA、ZIP） | 新增 |
| `backend/tests/test_import_parser.py` | 4 | 新增 |
| `backend/tests/test_import_package.py` | 5：目录/ZIP/安全（Zip Slip、绝对路径、symlink） | 新增 |
| `backend/tests/test_import_service.py` | 5：首次导入、幂等、ZIP、失败清理/重试、单 XML | 新增 |
| `backend/tests/test_import_api.py` | 2：上传/列表/详情、无效 ZIP | 新增 |
| `backend/tests/test_import_cli.py` | 1 | 新增 |

### 3.4 导入结果与证据

- `data/phi.db`（约 1.2 GB）：已导入真实数据；Git 忽略。
- `data/backups/phi-phase3-preimport-20261217-100428.db`：导入前空库备份；Git 忽略。
- `reports/phase-03/implementation_plan.md`：本阶段计划。
- `reports/phase-03/import_report.md`：实际导入数据质量报告。
- `reports/phase-03/import_actual.txt` / `import_summary_1.json`：第一次导入结果。
- `reports/phase-03/import_repeat.txt` / `import_summary_2.json`：重复导入结果。
- `reports/phase-03/parser_dry_run.txt`：解析器 dry run（不改库）。
- `reports/phase-03/source_hash_collision_check.txt`：creationDate 碰撞检查。
- `reports/phase-03/import_verification.txt` / `verify_import.py`：实际库核验与随机样本回溯。
- `reports/phase-03/db_stats.txt`：DB 内数量/分布统计。
- `reports/phase-03/imports_api_check.txt`：实际数据库下 API 列表/详情验证。
- `reports/phase-03/pre_import_backup.txt`、`lxml_install.txt`、`pytest_phase3.txt`、`pip_check.txt`、`compileall.txt`、`alembic_check.txt`、`frontend_regression.txt`、`final_verification.txt`。
- `reports/phase-03/self_review.md`：本报告。

---

## 4. 实际执行命令

```bash
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence/backend

# 新增 XML 解析依赖
.venv/bin/pip install lxml
.venv/bin/pip freeze > requirements.lock.txt

# 实际导入前备份
.venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db \
  ../data/backups/phi-phase3-preimport-20261217-100428.db

# dry run（读 XML、不写库）
.venv/bin/python - <<'PY'
from pathlib import Path
from app.importers.apple_health_xml import iter_health_items, ParseStats
# 统计 sample/workout/activity_summary、unique source_hash、invalid 等
PY

# 实际正式导入（第一次）
time .venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export

# 同一数据包重复导入（第二轮）
time .venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export

# source_hash 是否需要 creationDate（只读扫描）
.venv/bin/python ../reports/phase-03/check_source_hash_collisions.py

# 实际库核验 + 5 条随机样本回溯 XML
.venv/bin/python ../reports/phase-03/verify_import.py

# 最终回归
.venv/bin/pytest
.venv/bin/python -m compileall -q app tests
.venv/bin/pip check
.venv/bin/alembic check
(cd ../frontend && pnpm test)

# 实际 DB 上的 import API 读验证（TestClient）
.venv/bin/python - <<'PY'
from fastapi.testclient import TestClient
from app.main import app
# GET /api/v1/imports 和 /api/v1/imports/1
PY
```

---

## 5. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| 后端 pytest | **49 passed**，1 个既有 Starlette `httpx` 弃用警告 | `pytest_phase3.txt` |
| 前端回归 | 5 passed | `frontend_regression.txt` |
| 解析器 dry run | 57.5 秒；items 1,951,199；sample 1,950,277 / workout 65 / summary 857；unique hash 1,950,277 | `parser_dry_run.txt` |
| source_hash 碰撞检查 | 不含 creationDate：1,950,234 unique / 43 duplicates；含 creationDate：1,950,277 unique / 0 duplicates | `source_hash_collision_check.txt` |
| 第一次正式导入 | 1,950,277 samples、65 workouts、857 summaries、55 assets；inserted 1,950,277；skipped_nested 3；failed 0；耗时 457.75 秒 | `import_report.md`、`import_summary_1.json` |
| 第二次同包导入 | inserted 0；skipped_duplicate 1,950,277；workouts inserted 0；activities inserted 0；assets inserted 0；耗时 351.12 秒 | `import_report.md`、`import_summary_2.json` |
| 实际库计数 | health_samples 1,950,277；workouts 65；activity_summaries 857；source_assets 55；import_batches 2 | `db_stats.txt`、`import_verification.txt` |
| source_hash 唯一 | 1,950,277 distinct / 1,950,277 rows | `import_verification.txt` |
| 缺失值/时间顺序 | missing value 0；time order 0 | `import_verification.txt` |
| source_assets 哈希 | 55/55 与 Phase 0 manifest 一致 | `import_verification.txt` |
| 随机样本回溯 | 5/5 条字段完全一致，`VERIFY_OK` | `import_verification.txt` |
| 实际 DB API | `/api/v1/imports` 200，total 2；`/api/v1/imports/1` 200，elapsed 457.75 | `imports_api_check.txt` |
| `alembic check` | 无 drift：`No new upgrade operations detected.` | `alembic_check.txt` |
| `pip check` / `compileall` | 通过 | `pip_check.txt`、`compileall.txt` |
| 失败清理 | 单元测试：模拟第 2 个 chunk 失败后明细全部 0、批次 failed、可重试成功 | `test_import_service.py::test_failed_import_cleans_rows_and_can_be_retried` |
| ZIP 安全 | Zip Slip、绝对路径、symlink 均拒绝 | `test_import_package.py` |
| HRV 计数 | 4,256 HRV 记录 / 234,051 beats；未落库 | `import_summary_1.json`、`import_report.md` |
| metadata 计数 | 1,689,515 个 MetadataEntry；`source_record_id` 非空 689 条 | `import_summary_1.json`、`db_stats.txt` |

---

## 6. 导入前后数量解释

```text
XML 中 Record 元素总数           1,950,280
  顶层 Record                    1,950,277  -> health_samples
    其中 Record 类型               42
    invalid_record                0
  嵌套在 Workout 内的 Record      3          -> records_skipped_nested（不写入）
Workout                          65          -> workouts
ActivitySummary                  857         -> activity_summaries
附属文件                          55          -> source_assets
  healthkit_xml                  1
  cda_xml                        1（不解析）
  ecg_csv                        11（只做轻量索引）
  gpx                            42（只做轻量索引）
```

- 第一次导入后 `health_samples = 1,950,277`；第二次导入后仍为 `1,950,277`。
- 第二次批次：`records_seen=1,950,277`，`records_inserted=0`，`records_skipped_duplicate=1,950,277`，`records_skipped_nested=3`。
- `records_failed=0`、`records_unsupported=0`（42 类全部保留为原始样本，没有静默丢弃）。
- CDA 只索引文件，不作为 observation 入库；ECG/GPX 只索引，不作为健康样本；HRV 逐跳只计数不落库。

---

## 7. 验收闸门逐项检查（G3）

- [x] **能成功解析用户实际数据包**：正式 CLI 导入完成，batch 1 completed；见 `import_summary_1.json` / `import_report.md`。
- [x] **解析过程内存占用可控**：实现为 lxml `iterparse` + 逐元素释放，不加载完整 DOM；实际导入进程 RSS 观测约 220–250 MB，分块事务写入；dry run 57.5 秒。未在内存中构造 879 MB DOM。
- [x] **导入前后记录数量可解释**：见第 6 节；1,950,280 = 1,950,277 顶层 + 3 嵌套；65 Workout；857 ActivitySummary；55 assets；第二轮 0 新增。
- [x] **同一文件重复导入不会重复增加记录**：第二轮实际导入 `records_inserted=0`、`records_skipped_duplicate=1,950,277`；Workout/ActivitySummary/source_assets 同样 0 新增。
- [x] **导入失败可恢复，不留下脏批次**：`test_failed_import_cleans_rows_and_can_be_retried` 通过；失败时自动删除该批次的 samples/workouts/activities/assets，批次保留 `failed` + error_summary，后续重试成功。
- [x] **时间、单位、睡眠记录等关键类型通过样本核验**：随机样本与 XML 的 UTC 时间、单位、数值、metadata 等字段一致；睡眠 22,791 条、HRV 4,256 条、HR 300,582 条；单位与值通过解析器测试。
- [x] **随机抽样记录能回溯到源 XML**：seed 20261217 抽 5 条（ids 174411/691591/824623/1182801/1936035），5/5 字段一致，`VERIFY_OK`。
- [x] **数据质量报告真实反映解析结果**：`import_report.md` 与 `db_stats.txt`、`import_verification.txt` 均由实际 DB/导入 summary 生成；source_assets hash 55/55 与 Phase 0 manifest 一致。
- [x] **不支持的记录类型被明确统计，而不是静默丢弃**：`record_type_counts` 明确列出 42 类；嵌套 Record 3 条、HRV beats 234,051、CDA/ECG/GPX 文件级 index 均单独统计；实际所有 Record 类型均保留。

**G3 结论：通过，等待用户/主控审核；不进入 Phase 4。**

---

## 8. 已知事项与范围说明

- **导入耗时**：实际第一次 457.75 秒，重复 351.12 秒；数据库约 1.2 GB。当前是 CPU 密集的解析/幂等插入，MVP 可接受；后续可优化（例如进一步压缩 metadata JSON、调整批量写入实现）。
- **API 上传为同步处理**：`POST /api/v1/imports/apple-health` 适合 ZIP/XML 上传；1.28 GB 实际包按要求使用 CLI，避免浏览器大上传。API 仍未实现后台任务/队列。
- **原始包未改动**：只读导入；没有把 XML/ECG/GPX/DB 提交到 Git；`data/phi.db` 与 `data/backups/` 均被 `.gitignore` 忽略。
- **CDA/ECG/GPX**：CDA 只索引（不解析 observation）；ECG/GPX 只做文件级轻量计数索引，不解析为健康样本。
- **HRV**：逐跳 BPM 不落库；SDNN 作为普通 `health_samples` 入 4,256 条；summary 保留 beat 数量。
- **metadata**：全量 MetadataEntry 入库（1,689,515 项）+ `_source_creation_date`；`source_record_id` 仅 689 条有 sync identifier。存储体积较大，但保留数据完整。
- **字段口径**：`records_seen` 指顶层 Record；`records_skipped_nested` 另计 3 条；`workouts_inserted`/`activity_summaries_inserted` 仅新增数；`source_assets` 计数在 `summary_json`。
- **未做**：每日汇总、基线、趋势、异常评估、AI、前端导入页、HealthKit；`daily_metrics` 等 4 张分析表仍为空。

---

## 9. 方向一致性检查

- 是否符合产品定位：**是**。仍然围绕个人健康数据导入与长期分析；未做诊断/治疗。
- 是否优先个人历史基线：**是**（数据层已导入；基线尚在 Phase 4/5）。
- 是否区分事实/算法/AI：**是**。导入只存事实和来源；无 AI 结论。
- 是否保留来源/单位/时间/覆盖率：**是**。source/device、unit/original_unit、UTC/local_date/tz offset、metadata、batch 均可追溯。
- 是否保留未来 HealthKit/iOS 接入：**是**。API 前缀、数据模型、sync_state 未变。
- 是否避免不必要复杂度：**是**。未提前做 Phase 4/5/6/7；CDA/ECG/GPX 只做索引。
- 是否保护敏感数据：**是**。原始数据只读；DB、备份、.env 均忽略；AI 仍关闭；未发送任何健康数据到第三方。
- 是否存在未经证实健康结论：**否**。没有生成任何健康判断。
- 本阶段是否应暂停等待审核：**是**。已停止在 Phase 3，不进入 Phase 4。

---

## 10. 下一阶段建议

- 是否建议进入 Phase 4：**是，但需用户/主控审核通过后再进入**。
- Phase 4 将使用已导入的 `health_samples` 做每日指标口径（心率、静息心率、HRV、睡眠、步数、活动能量、运动、VO2max、血氧），以及个人基线和数据覆盖率。
- 需要先确认：
  1. 步数跨设备合并规则（Watch/iPhone 837 天重叠的实测口径）；
  2. 睡眠夜间归属/分期汇总口径；
  3. 活动能量/锻炼时间是否使用 ActivitySummary 优先；
  4. 各指标的最低有效天数/样本。
- 在审核通过前，不开始 Phase 4。
