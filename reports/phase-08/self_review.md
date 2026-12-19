# Phase 08 自审核报告

- 阶段：Phase 8（全链路测试与交付，V2.0 最后阶段）
- 日期：2026-12-19（Asia/Shanghai）
- 依据：V2.0《个人健康系统初步构建》Phase 8 与 G8
- 前置提交：`0eeb3fd`（Phase 7，G7 已获用户通过并明确“准许进入 P8”）
- 结论：**G8 自审核通过；全部 V2.0 交付项已实现；等待用户审核后宣布 V2.0 MVP 完成。未进入 V2.1/V2.5。**

## 1. 本阶段目标

- 目标：按 V2.0 任务书 Phase 8 完成全链路测试与交付——原始数据包完整导入→数据库/报告→每日汇总/个人基线/趋势→Dashboard/专项→AI 洞察与问答→重复/错误/空数据/API 失败→备份恢复→重启完整性→已知问题与迭代建议→部署与用户操作文档。
- 实际完成：
  1. 从**只读原始导出**打成的 ZIP（38 MB，55 文件，原包约 1.28 GB）在全新迁移的临时库完成全量导入：1,950,277 样本、42 类、9 来源、65 workouts、857 summaries、55 assets；随后 rebuild 产出 14,896 daily / 96 baseline / 120 assessment，digest 与正式库一致。
  2. 独立脚本（不 import 应用分析代码）从原始 `导出.xml` 重算 7 个日期 × 125 条日指标、96 基线、96+20+4 趋势 → **2,926 检查、0 mismatch**。
  3. API 50/50、边界/错误/空数据/AI降级 33/33、Chrome 1440/390 浏览器 31/31 通过；无 console error / exception / 横向溢出。
  4. 重复完整导入：`records_inserted=0`、`records_skipped_duplicate=1,950,277`，业务数据与 digest 不变，仅新增第二条 audit batch。
  5. 临时库：backup → 人为删除 297 daily / 4 baseline / 3 insights → restore → counts/digest 1:1、integrity=ok、外键 0；重启后 API 正常。正式库：在线 backup → 实际 restore → counts/digest 一致、integrity=ok。
  6. AI：临时库真实 `health_qa` 200 成功（审计 id 1、E1–E6、validation passed）；weekly/metric 两次新尝试 503 `ai_model_busy` 如实记录（审计 id 2/3，无伪造答案）；正式库已有 weekly id11 与 metric id5/6 成功并做了证据链核对。
  7. 完成部署指南、用户操作指南、V2.1/V2.5 路线、README 更新、known-issues 更新（P6-KI-01/04 关闭，其余与 P8-KI-01..06 明列）；敏感扫描 0 findings。
  8. 新增验证脚本、JSON/文本证据、14 张截图；未改后端业务代码/数据库 schema，无新依赖。

## 2. 变更文件

| 文件/目录 | 变更内容 | 新增/修改 |
|---|---|---|
| `README.md` | 当前阶段改为 Phase 8；更新 AI/审计计数 11、全链路测试摘要、部署文档链接、交付清单状态 | 修改 |
| `docs/known-issues.md` | P8 复核：P6-KI-01/04 关闭、P6-KI-02/03/05 保留；新增 P8-KI-01..06（provider 1305、重复导入耗时、同步上传、空库 UX、sleep_inbed 覆盖、无鉴权/chunk） | 修改 |
| `docs/deployment.md` | 首次安装、配置、迁移、导入/rebuild、开发/preview 启动、备份恢复、升级、安全、排障、检查命令 | 新增 |
| `docs/user-guide.md` | 用户导入步骤、页面导航、趋势标签、AI 使用/隐私、备份、FAQ | 新增 |
| `docs/roadmap.md` | V2.1 可靠性/分析深度和 V2.5 iOS HealthKit 路线（非承诺） | 新增 |
| `reports/phase-08/implementation_plan.md` | Phase 8 计划、范围映射、隔离策略、抽样日期/指标、验收清单 | 新增 |
| `reports/phase-08/full_chain_report.md` | 全链路导入/重复/边界/AI/浏览器实测结果 | 新增 |
| `reports/phase-08/independent_verification.md` | 独立抽样方法与结果，含 oracle 首版错误透明记录 | 新增 |
| `reports/phase-08/backup_restore_report.md` | 备份恢复/重启完整性报告 | 新增 |
| `reports/phase-08/quality_report.md` | 质量总览、G8 映射、V2.0 交付清单、限制、证据索引 | 新增 |
| `reports/phase-08/self_review.md` | 本文件 | 新增 |
| `reports/phase-08/scripts/*.py`, `browser_smoke_cdp.mjs` | 独立验证、API E2E、边界 API、AI live、AI 证据链、DB snapshot、敏感扫描、浏览器 smoke | 新增 |
| `reports/phase-08/evidence/*` | 导入/重建/API/边界/AI/备份恢复/扫描/回归日志与 JSON（含失败尝试与首版 oracle 记录） | 新增 |
| `reports/phase-08/screenshots/*.png` | 1440/390 真实数据浏览器截图 14 张 | 新增 |

**未修改**：`backend/app/**`、`backend/tests/**`、`frontend/src/**`、依赖 lock、数据库 schema/迁移（仍 `e44b06870772`）；未提交 `.env`、`data/phi.db`、备份、原始导出、`.venv`、`node_modules`、`dist`。

## 3. 实际执行命令（关键）

```bash
# 隔离库迁移（空库）
cd backend
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db .venv/bin/alembic upgrade head

# 原始导出 → 只读封装 ZIP → 完整导入（460.03s）
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.importers.cli import \
  /tmp/phi-phase8/raw/apple_health_export_p8.zip

# rebuild daily + baseline + assessment（7.15s）
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.analytics.cli rebuild

# 测试服务
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
# 边界隔离服务
DATABASE_URL=sqlite:////tmp/phi-phase8/edge/edge.db AI_ENABLED=false .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8011

# 验证脚本（均在 repo 根执行，使用 backend/.venv/bin/python）
backend/.venv/bin/python reports/phase-08/scripts/api_e2e_checks.py \
  --base http://127.0.0.1:8000 --db /tmp/phi-phase8/db/clean.db --out /tmp/phi-phase8/logs/api_e2e.json
backend/.venv/bin/python reports/phase-08/scripts/independent_verification.py \
  --db /tmp/phi-phase8/db/clean.db --xml /Users/a1-6/Downloads/apple_health_export/导出.xml \
  --out /tmp/phi-phase8/logs/independent_verification.json
backend/.venv/bin/python reports/phase-08/scripts/edge_api_checks.py \
  --base http://127.0.0.1:8011 --db /tmp/phi-phase8/edge/edge.db \
  --workdir /tmp/phi-phase8/edge --out /tmp/phi-phase8/logs/edge_cases.json
backend/.venv/bin/python reports/phase-08/scripts/ai_live_checks.py \
  --base http://127.0.0.1:8000 --out /tmp/phi-phase8/logs/ai_live.json
backend/.venv/bin/python reports/phase-08/scripts/ai_evidence_checks.py --db data/phi.db --out /tmp/phi-phase8/logs/ai_evidence_prod_before.json
backend/.venv/bin/python reports/phase-08/scripts/ai_evidence_checks.py --db /tmp/phi-phase8/db/clean.db --out /tmp/phi-phase8/logs/ai_evidence_clean.json

# 重复导入（351.52s）
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db \
  /usr/bin/time -p .venv/bin/python -m app.importers.cli import \
  /tmp/phi-phase8/raw/apple_health_export_p8.zip
DATABASE_URL=sqlite:////tmp/phi-phase8/db/clean.db .venv/bin/python -m app.analytics.cli rebuild

# 备份/恢复（先停目标库后端）
.venv/bin/python -m app.db.backup backup sqlite:////tmp/phi-phase8/db/clean.db /tmp/phi-phase8/backups/clean-full-p8.db
.venv/bin/python -m app.db.backup restore /tmp/phi-phase8/backups/clean-full-p8.db sqlite:////tmp/phi-phase8/db/clean.db
.venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db ../data/backups/phi-phase8-pre-restore-20261219-191827.db
.venv/bin/python -m app.db.backup restore ../data/backups/phi-phase8-pre-restore-20261219-191827.db sqlite:///../data/phi.db

# 浏览器 smoke 前：Vite + headless Chrome（Chrome 远程调试 9222）
pnpm dev --host 127.0.0.1 --port 5173
node reports/phase-08/scripts/browser_smoke_cdp.mjs

# 生产构建 / preview
VITE_API_BASE_URL=http://127.0.0.1:8000 pnpm build
pnpm preview --host 127.0.0.1 --port 5173

# 敏感扫描与最终回归
backend/.venv/bin/python reports/phase-08/scripts/sensitive_scan.py --out /tmp/phi-phase8/logs/sensitive_scan.json
cd backend && .venv/bin/pytest
cd ../frontend && pnpm test && pnpm type-check && pnpm build
```

（完整命令、环境变量与输出：见 `reports/phase-08/evidence/` 对应文件；测试脚本运行前后状态见 [implementation_plan.md](implementation_plan.md) 与各报告。）

## 4. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| 原始 ZIP 完整导入 | 1,950,277 / 42 / 9 / 65 / 857 / 55；0 failed；460.03s；0 异常 | [full_chain_report.md](full_chain_report.md)、[evidence/clean_import.txt](evidence/clean_import.txt) |
| 重建 | 14,896 daily、96 baseline（80/16）、120 assessment；7.15s；与正式库 digest 相同 | [evidence/analytics_rebuild.txt](evidence/analytics_rebuild.txt) |
| 独立抽样 | **2,926 checks / 0 mismatch**；7 日期、125 daily 行、五维；96 基线、96+20+4 趋势 | [independent_verification.md](independent_verification.md) |
| API 全链路 | **50/50**；series=DB、窗口/维度、导入批次、asset 类型 | [evidence/api_e2e.txt](evidence/api_e2e.txt) |
| 边界/错误/空/API失败 | **33/33** | [evidence/edge_cases.txt](evidence/edge_cases.txt) |
| 重复导入 | inserted=0，duplicate=1,950,277；业务 counts/digest 不变；仅 +1 batch；351.52s | [evidence/duplicate_import_summary.txt](evidence/duplicate_import_summary.txt) |
| AI live（临时库） | health_qa 200 success（id 1，validation passed，E1–E6）；weekly/metric 各 1 次 503 `ai_model_busy`（id 2/3） | [evidence/ai_live.txt](evidence/ai_live.txt) |
| AI 证据链 | 正式库 3 success + 临时库 1 success：0 problems；数字/证据引用核对通过 | [evidence/ai_evidence_prod.txt](evidence/ai_evidence_prod.txt)、[ai_evidence_clean.txt](evidence/ai_evidence_clean.txt) |
| 备份恢复 | clean backup 11.11s / restore 25.75s；删 297 daily+4 baseline+3 insights → 恢复 1:1；prod backup 10.70s / restore 23.81s，前后一致 | [backup_restore_report.md](backup_restore_report.md) |
| 重启完整性 | health ok；imports=2、insights=3、overview 30=attention/fluctuating、heart 30d 30 points | [evidence/restart_check.txt](evidence/restart_check.txt) |
| 浏览器 1440/390 | **31/31** 通过；console errors 0、exceptions 0；14 截图 | [evidence/browser_smoke.txt](evidence/browser_smoke.txt)、[screenshots/](screenshots/) |
| 生产 build/preview | build 通过 490ms；preview Dashboard 读取真实 API 数据（75% 覆盖） | [evidence/preview_check.txt](evidence/preview_check.txt) |
| 敏感数据扫描 | tracked 452 / artifacts 361 / logs 88；history/DB/API 全部未发现 key；0 findings | [evidence/sensitive_scan.txt](evidence/sensitive_scan.txt) |
| 后端 pytest | **131 passed**，1 个既有 warning | [evidence/backend_pytest.txt](evidence/backend_pytest.txt) |
| 前端 Vitest | **29 passed**（8 files） | [evidence/frontend_test.txt](evidence/frontend_test.txt) |
| type-check / build | 通过 / 通过；ECharts chunk >500kB 警告（非阻塞） | [evidence/frontend_typecheck.txt](evidence/frontend_typecheck.txt)、[frontend_build.txt](evidence/frontend_build.txt) |
| 依赖/迁移 | pip check 无问题；`alembic check` 无新操作；compileall OK | 最终 [final_verification.txt](final_verification.txt) |

## 5. 验收闸门逐项检查（G8）

- [x] **完整链路可从头到尾运行**：原始 ZIP（38MB/1.28GB 原始目录）→ 全新库迁移 → 导入 → rebuild → API → 1440/390 浏览器 → AI → 备份/恢复 → 重启；见 [full_chain_report.md](full_chain_report.md)。
- [x] **关键指标与独立抽样计算一致**：独立脚本从原始 XML 重算 7 日期 × 125 行（全部五维）+ 96 基线 + 96 metric + 20 维度 + 4 overall，**2,926 检查 0 mismatch**；见 [independent_verification.md](independent_verification.md)。
- [x] **重复导入不会污染数据**：同 ZIP 完整第二次导入 inserted=0、skipped=1,950,277；仅批次审计多 1 行；业务表/digest/标签分布不变；见第 5 节、[evidence/duplicate_import_summary.txt](evidence/duplicate_import_summary.txt)。
- [x] **AI 结论有证据可追溯**：health_qa 真实 success id 1（E1–E6、12 claims、validation passed）；正式库 weekly id11 / metric id5,6 可追溯；所有成功洞察 `problems=0`；失败 1305 只留 failed 审计、无成功文本。
- [x] **API Key 和敏感数据未泄露**：敏感扫描 0 findings；`.env` 未 tracked、已 ignored；git history 不含 key；DB 文本/API 响应/日志无 key；无原始 XML/GPX/DB/备份/dist 被 tracked；AI 证据无原始 XML/GPS。
- [x] **备份恢复经过实际测试**：clean 库破坏性丢失后恢复 1:1；正式库真实 restore；`integrity_check=ok`、外键 0；重启后数据一致。
- [x] **所有核心测试结果真实记录**：命令、耗时、计数、失败尝试（1305、首版 oracle 错误）与 JSON/截图均在 `evidence/`；没有删掉失败记录。
- [x] **已知缺陷明确列出，没有隐瞒**：[docs/known-issues.md](../../docs/known-issues.md) 明列 P6-KI-02/03/05 与 P8-KI-01..06；关闭项也注明依据。
- [x] **README 能让另一位开发者按步骤启动项目**：README + [docs/deployment.md](../../docs/deployment.md) 提供 venv/pip/pnpm、.env、迁移、导入/rebuild、启动/preview、验证、备份、排障；边界库从空库到 API/rebuild、临时库全链路、preview 实测。

**G8 结论：通过（自审核）。** 未以未验证 AI 输出或静态假数据通过任何检查。

## 6. 未解决问题

- **provider 1305 间歇（P8-KI-01 / P6-KI-05）**：P8 临时库 health_qa 成功后 weekly_summary、metric_trend 连续两个调用仍 503 `ai_model_busy`（只各尝试 1 次）；结构清晰、含 fallback/audit，但用户可能看到不可用。影响：需稍后重试；不阻塞 G8（三种流程历史已有真实成功；非 AI 全可用）。
- **P6-KI-02 措辞残留**（旧 metric_trend id5/6 含“无显著偏离/不显著”）、**P6-KI-03 prompt 仍 v1**：P8 未改 prompt/过滤，保留到 V2.1。
- **P8-KI-02 重复导入性能**：全量重复导入 351.5s（正确但慢）；**P8-KI-03 同步网页上传**、无进度队列。
- **P8-KI-04 空库 Dashboard UX**：无 overview 时 API 404，前端为错误态而非新手引导（不伪造数据）。
- **P8-KI-05 sleep_inbed 覆盖**止于 2026-08-29（708 天）；其他睡眠指标到 2026-12-16，UI 诚实显示不足；原因待 V2.1 核对原始导出。
- **P8-KI-06**：无登录/仅本机 loopback；ECharts chunk ~1.1MB 警告。
- 备份/恢复在停库时测试，未测试并发写入中备份；浏览器 smoke 是手动脚本，未纳入 CI。
- 详细影响/关闭条件/建议见 [docs/known-issues.md](../../docs/known-issues.md)。

## 7. 方向一致性检查

- **是否符合 V2.0 产品定位**：是。仍为本地单用户个人健康数据分析；真实数据驱动、无 0–100 健康分、无医疗诊断、无因果结论；所有缺口与失败均可见。
- **是否破坏未来 iOS 接入能力**：否。数据模型、导入幂等、API 与工具边界未改；Apple Health ZIP/XML 导入与结构化 API 保留；V2.5 iOS HealthKit 路线写入 [docs/roadmap.md](../../docs/roadmap.md) 待批准。
- **是否引入不必要的复杂度**：否。Phase 8 未改应用代码/schema/依赖；仅新增验证脚本、文档与证据。已知 1305/性能问题保持透明而非隐藏。
- **是否存在未经证实的健康结论**：否。确定性统计由后端计算，独立重算一致；不足指标不生成方向结论（如 vo2max 30d、sleep partial），AI validation 通过且所有数字/证据可追溯；失败尝试无回答文本。趋势文本明确“仅统计，不构成医疗建议，不推断因果”。
- **是否保护敏感数据**：是。API Key 不泄露；原始 XML/GPS/ECG/DB/备份不提交；AI 只发送结构化证据；只读工具边界保留。

## 8. 下一阶段建议

- **是否建议进入下一阶段**：建议先由用户审核并接受 G8；若无问题，**V2.0 MVP 可宣布完成**。V2.0 任务书没有 Phase 9；不建议自动开始 V2.1/V2.5。
- **前置条件**：用户审核 G8 与交付清单；如批准 V2.1，优先关闭 P6-KI-02/03、做 provider 1305 重试/换模型、增量导入/异步上传、空库引导、ECharts 按需引入、鉴权/本地安全与自动化浏览器 E2E。V2.5 再做 Swift/SwiftUI HealthKit 数据桥接，不提前开发完整 iOS App。
