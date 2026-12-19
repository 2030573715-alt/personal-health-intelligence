# Phase 8 实施与测试计划：全链路测试与交付

- 阶段：Phase 8（V2.0 最后一个阶段）
- 前置：Phase 7 提交 `0eeb3fd`，G7 已由用户通过并明确“准许进入 P8”
- 原则：真实数据、独立验证、隔离数据库、不修改原始数据包、不打印或提交 API Key
- 起点：`data/phi.db` = 1,950,277 条 health_samples、42 类、9 个来源、65 workouts、857 activity_summaries、55 source_assets、14,896 daily_metrics、96 health_baselines、120 health_assessments、11 health_insights（3 success + 8 failed；含 id 11 weekly_summary success）

## 1. 范围（对照 V2.0 任务书 Phase 8）

| 任务书要求 | 本阶段做法 | 证据 |
|---|---|---|
| 从原始 ZIP/XML 完整导入 | 从原始 `~/Downloads/apple_health_export` 只读打包出 38 MB ZIP（`/tmp/phi-phase8/raw/apple_health_export_p8.zip`，sha256 记录在案），在全新迁移的 `/tmp/phi-phase8/db/clean.db` 用 CLI 完整导入 | `full_chain_report.md`、`clean_import.txt` |
| 检查数据库记录与导入报告 | 对临时库逐表计数、批次字段与 summary_json 核对 1,950,277/65/857/55、42 类、9 来源；对照原始 XML 独立计数 | `e2e_checks.json`、独立脚本 |
| 检查每日汇总、个人基线和趋势 | 独立脚本从原始 XML 重算 7 个日期 × 全部 24 指标（含步数分钟摊分、睡眠醒来日归属、ActivitySummary、Workout）；独立重算 96 条 baseline、96 条 metric trend、20 维度 + 4 overall 聚合 | `independent_verification.json`、`independent_verification.txt` |
| 检查 Dashboard 与专项页面 | 临时干净库启动后端，headless Chrome 1440/390 打开 Dashboard、五维、趋势、AI、档案，检查真实 API 数字与 UI 一致、无 console error/溢出 | `browser_smoke.txt`、`screenshots/` |
| 检查 AI 洞察和问答 | 在临时库(不污染正式库)尝试真实 weekly_summary、metric_trend、health_qa；检查 evidence/validation；若 provider 仍失败按已知问题如实记录；另外验证 AI 关闭时降级和现有 id 11 证据链 | `ai_live.txt`、`ai_checks.json` |
| 重复导入 | 在临时库对同一 ZIP 再执行一次完整 CLI 导入；断言 inserted=0、skipped=1,950,277、counts 不变、分析结果不变 | `duplicate_import.txt`、`e2e_checks.json` |
| 错误文件 | 空文件、伪装 ZIP、路径穿越 ZIP、无 HealthData XML、格式错误 XML：记录 HTTP 状态/错误码/失败批次清理 | `edge_cases.txt`、`e2e_checks.json` |
| 大文件 | 原始导出 1.28 GB 目录打包成 38 MB ZIP（1,239,180,000+ 解压字节），完整导入验证无上限问题；记录耗时/内存/DB 大小 | `clean_import.txt`、`full_chain_report.md` |
| 空数据 | 仅含 HealthData 根的空 XML，验证完成导入 0 条后非 AI API 行为与诚实空状态 | `edge_cases.txt` |
| API 失败/超时 | AI_ENABLED=false 降级；本地 stub provider 超时/500 验证结构化 503 + audit + fallback；写请求校验错误 422；404/400；非 AI 功能保持正常 | `edge_cases.txt`、`e2e_checks.json` |
| 备份恢复 | 停止服务 → 在线 backup API 备份 → 修改/删除标记 → restore → integrity_check、schema、关键表计数/内容一致；提供服务重启后一致性 | `backup_restore.txt`、`backup_restore_report.md` |
| 服务重启后完整性 | 停止并重启后端，比较表计数/分析输出；验证 `/system/health` 与页面可用 | `restart_check.txt`、`backup_restore.txt` |
| AI 证据链与敏感数据 | 验证 structured_answer 的每条 observation 的 evidence id 存在于 evidence_map；数字在 evidence 中可找到；回答带 caveat；扫描源码/报告/DB/日志无 API Key、无原始 XML/GPS 注入 prompt；检查 /ai/status 不回传 Key | `ai_checks.json`、`sensitive_scan.txt` |
| 已知问题与后续路线 | 更新 `docs/known-issues.md`（P6-KI 逐项重测/更新，不隐瞒），新增 P8 观察；写 V2.1/V2.5 路线 | `docs/roadmap.md`、`docs/known-issues.md` |
| 部署和用户操作文档 | `docs/deployment.md`（本地部署、生产本地构建、启动/停止、备份、升级、故障处理）与 `docs/user-guide.md`（全流程使用）；README 更新并逐步验证可复现 | `docs/deployment.md`、`docs/user-guide.md`、README.md |

## 2. 隔离策略

- 原始导出只读，不复制进仓库；临时 ZIP/DB/备份均在 `/tmp/phi-phase8/`，测试结束不提交。
- 全链路导入和 AI live 使用 **全新迁移的临时库**，不改正式 `data/phi.db` 的导入/分析/审计数据。
- 正式库只做：读取计数、在线备份（写入 `data/backups/` 的 Git 忽略文件）、备份/恢复实测（恢复前再次安全备份并比较前后计数）。
- 原 `health_insights` id 1–11 保留不动；Phase 8 新 AI 调用在临时库产生审计，不删除。
- 原始包不只是“抽查数字”：独立脚本用 lxml 流式读取原始 `导出.xml`，不复用 `app.*` 业务代码。

## 3. 测试数据

- 原始导出：`/Users/a1-6/Downloads/apple_health_export/`（`导出.xml` 879,201,496 bytes、`export_cda.xml` 389,629,756 bytes、11 个 ECG CSV、42 个 GPX，共 55 文件）。
- 导入用 ZIP：原始 55 文件打包，38,806,487 bytes；sha256 记录在 `full_chain_report.md`。
- 独立抽样日期（覆盖 heart/sleep/activity/fitness/vitality，含 2 个 workout 日）：
  `2026-12-16, 2026-12-10, 2026-03-15, 2025-11-15, 2024-10-20, 2026-04-12, 2026-04-15`。
- 独立抽样指标：24 个注册指标全量（7 日期 × 当日有数据指标），不挑选“好看的数值”。

## 4. 执行顺序

1. 记录 Phase 8 前状态（数据库表计数、insight 状态）。
2. 生成原始包 ZIP、创建并迁移 `clean.db`；执行完整 ZIP 导入和 analytics rebuild；保存命令输出、耗时、表计数。
3. 运行独立验证脚本；修复不一致（如有）前保留原始失败记录，修正后重跑并记录。
4. 启动隔离后端（`DATABASE_URL=clean.db`，端口 8010/8000），执行 API 全链路与 edge-case 自动化；重复导入；API failure 场景。
5. 对临时库进行备份/恢复/重启完整性演练；对正式库执行在线备份与一次真实恢复演练并在恢复后立即验证（所有服务停止 → backup → restore → integrity/行数 → 重启）。
6. 浏览器验收 Dashboard/五维/趋势/AI/档案；保存 1440/390 截图与 console 检查结果；如尝试 AI live 则在临时库上执行。
7. 写部署/用户/路线文档；更新 known-issues；汇总证据到 reports/phase-08；跑全量测试/类型检查/构建/链接检查/diff check；提交。
8. G8 自审核；若全部通过，等待用户审核，不进入后续未批准工作。

## 5. 验收前自检清单

- [ ] 完整链路（原始 ZIP → 导入 → rebuild → API → 浏览器）可重复执行
- [ ] 独立抽样（≥3 日期、≥3 维度）全部一致
- [ ] 重复导入不改变业务表计数/分析结果
- [ ] 失败文件不留下半成品行，批次审计可追溯
- [ ] 备份恢复与重启完整性实际执行且有一致性证据
- [ ] AI 证据可追溯或如实列为未关闭缺陷；不影响非 AI 功能
- [ ] API Key/敏感数据扫描无泄露
- [ ] README/docs 可让另一开发者按步骤启动
- [ ] 所有核心结论有对应命令输出/文件
