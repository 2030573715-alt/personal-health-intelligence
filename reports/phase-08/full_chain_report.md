# Phase 8 全链路测试报告

- 日期：2026-12-19（Asia/Shanghai）
- 目标：在不改动正式库内容和原始导出文件的前提下，从原始 Apple Health ZIP 开始，走通导入→数据库→日指标/基线/趋势→API→浏览器→AI 审计→备份恢复。
- 结论：**完整链路可重复运行；独立、边界、浏览器与恢复检查全部通过。** 详细 G8 自检见 [self_review.md](self_review.md)。

## 1. 隔离环境与输入

| 项 | 值 |
|---|---|
| 原始导出（只读） | `/Users/a1-6/Downloads/apple_health_export/`（约 1.28 GB；`导出.xml` 879,201,496 bytes；`export_cda.xml` 389,629,756 bytes；11 ECG CSV、42 GPX，合计 55 文件） |
| 测试 ZIP | `/tmp/phi-phase8/raw/apple_health_export_p8.zip`，39,806,487 bytes，sha256 `b1fcc793c2922ab885485e9dfebff80491eb85b8c9de08ba8ae00cd00cef498d`（原始 55 文件打包，未改内容） |
| 临时数据库 | `/tmp/phi-phase8/db/clean.db`，从空库执行 `alembic upgrade head` 到 `e44b06870772` |
| 隔离方式 | `DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db`；正式 `data/phi.db` 只用于只读对照、备份和恢复演练 |
| 原始数据只读 | 仅只读扫描/打包；未修改、移动或提交原始 XML/GPX/ECG |

首次迁移证据：[evidence/clean_migrate.txt](evidence/clean_migrate.txt)（`Running upgrade -> e44b06870772`）。ZIP 打包记录：[evidence/make_zip.txt](evidence/make_zip.txt)。

## 2. 原始 ZIP 完整导入

```bash
cd backend
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.importers.cli import \
  /tmp/phi-phase8/raw/apple_health_export_p8.zip
```

- **真实耗时 460.03 秒**，退出码 0（`/usr/bin/time -p`）。
- 完整 CLI 输出：[evidence/clean_import.txt](evidence/clean_import.txt)、[evidence/clean_import_time.txt](evidence/clean_import_time.txt)。
- 批次 id 1：`source_kind=zip`，`file_name=apple_health_export_p8.zip`，`status=completed`。

| 检查项 | 结果 | 说明 |
|---|---:|---|
| `health_samples` | **1,950,277** | `records_seen=1,950,277`、`records_inserted=1,950,277`、`records_failed=0` |
| 样本类型 | **42 类** | 与批次 `summary_json.record_type_counts` 一致 |
| 来源 | **9 个** | 与 `source_counts` 一致 |
| `workouts` | **65** | `workouts_inserted=65`；Workout 内嵌套 Record 3 条仅计数 |
| `activity_summaries` | **857** | `activity_summaries_inserted=857` |
| `source_assets` | **55** | healthkit_xml 1 + cda_xml 1 + ecg_csv 11 + gpx 42；`source_assets_inserted=55` |
| `records_skipped_nested` | **3** | `records_skipped_nested=3`（WorkoutEffortScore 嵌套重复） |
| `records_unsupported` / 无效 | **0 / 0** | `invalid_records=0`、`invalid_workouts=0`、`invalid_activity_summaries=0` |
| 元数据/HRV | 1,689,515 / 4,256 记录、234,051 beats | HRV 逐跳不落库，仅 summary 计数（设计） |
| 设备硬件分组 | Watch5,2 824,853；Watch7,18 154,408；iPhone10,3 88,375；iPhone16,2 316,405 | S5/S11 合并为同一来源组，不拆指标 |
| 导出信息 | `export_version=17`、`locale=zh_CN` | `export_date=2026-12-16 21:59:36 +0800` |

导入后临时库业务表与正式库的相同：1,950,277 / 65 / 857 / 55。批次字段含 `records_skipped_duplicate=0`，因此这次**不是重复导入**。同一原始目录在 P3 的正式首次导入为 1,950,277；本阶段从 ZIP 再导入得到相同业务计数，说明 ZIP 路径与目录/XML 路径等价。

## 3. 临时库重建与正式库对照

```bash
cd backend
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.analytics.cli rebuild
```

- **真实耗时 7.15 秒**，退出码 0；[evidence/analytics_rebuild.txt](evidence/analytics_rebuild.txt)、[evidence/analytics_rebuild_time.txt](evidence/analytics_rebuild_time.txt)。
- 结果：`daily_metrics=14,896`（24 指标）；`health_baselines=96`（80 sufficient / 16 insufficient）；`health_assessments=120`（96 metric + 20 dimension + 4 overall）。
- 指标标签合计：improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient_data 29。
- 与正式库比较（`daily_digest`、`baseline_digest`、`assessment_digest` 都排除 `computed_at` 等时间列）：**三份内容 digest 完全相等，标签分布完全相等**；见 [evidence/clean_snapshot_pre_api.json](evidence/clean_snapshot_pre_api.json)、[evidence/prod_snapshot_for_compare.json](evidence/prod_snapshot_for_compare.json)。

## 4. HTTP 全链路（清洗后的真实 API）

隔离后端：`DATABASE_URL=…clean.db .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`。
[evidence/api_e2e.txt](evidence/api_e2e.txt) / [api_e2e.json](evidence/api_e2e.json)：**50 项检查通过，0 失败**。覆盖：

- `/system/health` ok；`/metrics` 24 个定义，24 个 available，`valid_days` 合计 14,896；heart_rate 847 天、方向 `lower_is_better`。
- `/metrics/heart_rate/series?window=30` 的 30 个点逐点等于 SQLite 的 `value_mean/value_min/value_max/sample_count`；`valid_days=30`、`sufficient=true`、coverage 1.0。
- `vo2max 30d` 只有 5 个有效日 <20：`sufficient=false`，无补零，points 数=valid_days；`vo2max/trend?window=30` 为 `insufficient_data`。
- 未来 `end_date` 被夹到最新数据 2026-12-16；all-history 从 steps 首个日 2023-05-29 开始；缺失指标 404。
- 4 个基线窗口 `30/90/365/all`，heart_rate 的 30d 中位数/P25/P75/有效天数与 DB 一致。
- 4 个窗口的 overview 各有 24 metric + 5 dimension，period_end=2026-12-16；overall trend label 与 DB 一致；5 个维度 30d 的成员数（3/6/5/4/6）与 `overall` 的 24 个成员正确。
- 导入批次 = 1 条 completed ZIP：1,950,277/65/857/55、0 failed，summary 42 类/9 来源；DB 总数完全一致；资产类型分布 1/1/11/42。
- `/ai/status` 无 Key 字段；`/insights` 可用（当时 0 条）。之后 AI live 检查为独立阶段，见第 7 节；早先通过的 50 项不依赖 AI。

> 在该 API 检查之后，同一个临时库又执行了完整重复导入，因此最终临时库有 2 条 import_batches，业务计数不变。详见第 5 节。

## 5. 重复导入（同一 1.28 GB 原始 ZIP 第二次完整导入）

```bash
cd backend
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.importers.cli import \
  /tmp/phi-phase8/raw/apple_health_export_p8.zip
```

| 字段 | 结果 |
|---|---|
| 新批次 | id 2，`status=completed`，`source_kind=zip`，文件同 sha256 |
| 真实耗时 | **351.52 秒**（退出码 0） |
| `records_seen` | 1,950,277 |
| `records_inserted` | **0** |
| `records_skipped_duplicate` | **1,950,277** |
| `records_skipped_nested` / `records_failed` | 3 / 0 |
| `workouts_inserted` / `workouts_skipped_duplicate` | 0 / 65 |
| `activity_summaries_inserted` / skipped | 0 / 857 |
| `source_assets_inserted` / skipped | 0 / 55 |

比较 [snapshot_before_duplicate.json](evidence/snapshot_before_duplicate.json) 与 [snapshot_after_duplicate.json](evidence/snapshot_after_duplicate.json)：

- 唯一计数变化是 `import_batches: 1→2`（增加的是重复批次审计）。
- `health_samples`、`workouts`、`activity_summaries`、`source_assets`、`daily_metrics`、`health_baselines`、`health_assessments` 及 7 项内容 digest / 标签分布全部相同。
- 复跑 `analytics.cli rebuild` 后再比较：[snapshot_after_duplicate_rebuild.json](evidence/snapshot_after_duplicate_rebuild.json) 与 before 的 daily/baseline/assessment digest、标签分布仍完全相同。
- `GET /api/v1/imports` 显示 batch 1（inserted 1,950,277）和 batch 2（inserted 0、skipped 1,950,277、completed）。
- 完整摘要见 [evidence/duplicate_import_summary.txt](evidence/duplicate_import_summary.txt)、[evidence/duplicate_import.txt](evidence/duplicate_import.txt)、[duplicate_import_time.txt](evidence/duplicate_import_time.txt)。

> 注：重复导入仍需要全量解析，耗时约 351 秒；无重复/脏数据，但性能负担记录在 P8-KI-02（不阻塞 G8）。

## 6. 边界、错误、空数据与 API 失败

隔离边界库同样由 `alembic upgrade head` 新建；隔离服务端口 8011 以 `AI_ENABLED=false` 启动。33 项边界 HTTP 检查全部通过（[evidence/edge_cases.txt](evidence/edge_cases.txt)、[edge_cases.json](evidence/edge_cases.json)）：

| 输入/场景 | 实际结果 |
|---|---|
| 0 字节 `empty.zip` | 400 `invalid_package`（不是 HealthData），无批次污染 |
| 非 ZIP 字节的 `.zip` | 400 `invalid_package` |
| ZIP 成员 `../phi-p8-slip-probe.txt` | 400 `invalid_package`；逃逸探针文件不存在，无目录穿越 |
| 无 HealthData 的 ZIP | 400 `invalid_package` |
| 损坏 XML | 422 `import_failed`，返回 `details.batch_id=1`；`import_batches` 保留 failed 审计；该批次 `health_samples/workouts/activity_summaries/source_assets` 清理后均为 0；error_summary 含 XMLSyntaxError |
| 空 HealthData XML | 201 `completed`，`records_seen=0/records_inserted=0/records_failed=0`；不制造虚假 series |
| 有效小 ZIP（2 heart_rate + 1 sleep 记录） | 201 completed，`records_inserted=3`、1 个 XML 资产 |
| 同一个小 ZIP 再次上传 | 201 completed，`records_inserted=0`、`records_skipped_duplicate=3`；样本仍 3 |
| 清空后 / 没评估的库 | metrics catalog 仍返回 24，series/overview 诚实 404；无捏造数据 |
| 小 ZIP 后执行 rebuild | 成功：daily 3 行（heart_rate 1 + sleep_total/sleep_core 2）、96 metric + 20 dimension + 4 overall 评估；heart_rate 30d overview 全 insufficient_data，无过确定结论 |
| `AI_ENABLED=false` 的 `/ai/chat`、`/ai/insights/generate` | 503 `ai_disabled` 含 `fallback`，不产生 `health_insights` 行；非 AI series 仍 200 |
| 错误参数 | unknown metric 404 `not_found`；trend window=all 400 `http_error`；overview window=all 422 `validation_error`；空 chat question 422；多字段 422；imports limit=101 422；未知路由 404；missing import 404 |
| imports 列表 | 同时包含 failed 与 completed 审计批次（total=4） |

> 空数据/未 rebuild 时 Dashboard 的错误态不够友好（P8-KI-04，非阻塞）；API 不伪造成功数据。

## 7. AI：真实调用、失败与证据链

在临时库上（API 端口 8000，AI enabled=true，模型 glm-4.7-flash）。详情：[evidence/ai_live.txt](evidence/ai_live.txt) / [ai_live.json](evidence/ai_live.json)。

| 调用（各 1 次，用户主动 POST） | HTTP | 结果 |
|---|---|---|
| `POST /api/v1/ai/chat`（问 30 天心率/睡眠变化及数据不足） | **200** | **成功**，审计 id 1，`health-qa-v1`，11.79s；validation：output_schema/numeric_grounding/safety 全 passed；6 个只读工具调用，E1–E6，12 条 claim 全部有 evidence id；usage 完整；未存原始 question 字段，仅 `question_sha256` + `question_redacted` |
| `POST /api/v1/ai/insights/generate {"kind":"weekly_summary"}` | 503 | `ai_model_busy`（智谱访问量 1305），0.2s；fallback + audit id 2；无回答文本，审计保留 failed |
| `POST /api/v1/ai/insights/generate {"kind":"metric_trend","metric":"heart_rate","window":"30"}` | 503 | `ai_model_busy`，0.21s；audit id 3；无回答文本 |

- AI 调用前临时库 `health_insights=0`；调用后 =3（1 success + 2 failed）。所有失败均结构化返回，**没有伪造成功答案**。
- 正式库（只读核对）：`health_insights` = 11 条（3 success：id 5/6 metric_trend、id 11 weekly_summary；8 failed）。其中 id 11 是 2026-12-17 16:25 的 weekly_summary success（早于 P8），validation 三项 passed、1 个工具调用 E1、3 个 data_gaps。
- [evidence/ai_evidence_prod.txt](evidence/ai_evidence_prod.txt)：3 条 success 全部 `problems=0`；[evidence/ai_evidence_clean.txt](evidence/ai_evidence_clean.txt)：P8 health_qa success `problems=0`。独立脚本核对每个 claim 的 evidence id 存在、工具调用都有 evidence 映射、validation passed、data_gaps 字段一致、usage/provider request id/finish reason 非空，并做数值可追溯的 best-effort 检查（±0.005，与产品口径一致）；成功洞察 evidence 中未发现 `<HealthData`/`<?xml`/GPS 经纬度等原始敏感标记。
- 证据 JSON 中找到数值 382.425 等原始统计，展示文本 382.43 经产品校验规则允许；独立检查修正为同一 ±0.005 容差后通过。
- AI 结果不改变非 AI 数据；前端打开 AI 页面只 GET 历史/状态，页面加载前后 `health_insights` 数不变（浏览器 smoke 断言）。
- P6-KI-01 在 P8 达到关闭条件（真实 health_qa 成功 + 正式库真实 weekly 成功）；P6-KI-05/P8-KI-01 的 provider 1305 间歇失败仍如实保留。

## 8. 浏览器与生产构建

- 1440×1100 与 390×844 的真实 Chrome CDP smoke：**31 项检查通过，0 失败；`EXCEPTIONS []`、`CONSOLE_ERRORS []`**。记录：[evidence/browser_smoke.txt](evidence/browser_smoke.txt)；截图：[screenshots/](screenshots/)。
- Dashboard：显示真实 API 的 30d 总体状态“值得关注”和 `24/18 sufficient/6 insufficient`（覆盖 75%）；切 7 天后 URL 与摘要/数据变化。
- 五维：heart 3 成员、sleep 6（partial 警示+成员图）、fitness 5、activity 4、vitality 6 成员全部加载；heart 切 7 天更新 URL/期间；无横向溢出。
- 趋势：heart_rate 30d 有 ECharts canvas；切换 vo2max（5/30 天 <20）后 canvas 消失、显示数据不足原因（与 API sufficient=false 一致）。
- AI：历史 3 条；选择 health_qa success #1 显示答案、6 个证据 pill、三项校验“通过”、数据依据；选 #2 显示 `ai_model_busy`、无 answer-block、有 audit id；页面打开不新增模型调用。
- 档案：24 个指标档案行、2 条导入历史（原始 ZIP + 重复）、导入历史与后端健康检查。
- 移动：9 个路由全部 `scrollWidth == innerWidth`；抽屉打开有遮罩并锁 body 滚动，导航后关闭。
- 404 页面可访问；桌面宽度各级页面无横向溢出。
- 生产构建：`VITE_API_BASE_URL=http://127.0.0.1:8000 pnpm build` 成功（490ms），`pnpm preview --host 127.0.0.1 --port 5173` 后 Chrome 加载 Dashboard，显示指标覆盖 75%、值得关注状态与真实 API 数据，无 console error（[evidence/preview_build.txt](evidence/preview_build.txt)、[evidence/preview_check.txt](evidence/preview_check.txt)）。dev 模式的 Vite 代理与 preview 的绝对 API 地址两种路径都验证。

## 9. 备份、恢复、重启

详见 [backup_restore_report.md](backup_restore_report.md)。摘要：clean 库完整备份→删除 daily/baseline/insights→恢复→计数与 digest 1:1；正式库在线 backup 后实际 restore，前后 counts/digests 相同，`integrity_check=ok`、外键 0 违例；恢复后重启后端，`/system/health`、imports、insights、overview 与 heart series 均正常。

## 10. 结论

完整链路（原始 ZIP → SQLite → 重建 → HTTP → UI → AI 审计 → 备份/恢复/重启）在隔离库实测通过；独立重算的 7 个日期、125 条 daily 值、96 基线、96+20+4 趋势结果与数据库一致；重复导入不污染数据；失败输入有结构化错误且不留下半成品；API Key 未泄露；已知问题已列于 [docs/known-issues.md](../../docs/known-issues.md)。**G8 自审核通过，待用户审核。**
