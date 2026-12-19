# 待解决问题 / 已知限制

> 更新时间：2026-12-19（Phase 8 全链路测试与交付）
> 本文记录 V2.0 MVP 仍未关闭或按设计保留的事项。没有隐瞒失败尝试；关闭项保留历史记录。

## 1. Phase 6（GLM AI 服务）后续重测结果

Phase 8 在一个**全新导入/重建的临时库**上重试 AI，并核对正式库已有审计。结果如下：

| ID | 问题 | Phase 8 结果 / 当前状态 | 关闭条件 / 后续动作 |
|---|---|---|---|
| P6-KI-01 | `weekly_summary` / `health_qa` 尚未取得真实智谱成功结果 | **已关闭（P8）**：临时库 `health_qa` 真实 HTTP 200 成功（审计 id 1，prompt `health-qa-v1`，validation 三项 passed，6 个工具调用 E1–E6，evidence/usage 完整）；正式库已有真实 `weekly_summary` 成功审计 id 11（2026-12-17 16:25，validation passed，E1，data_gaps 3 项，我们需要保留）。P8 新尝试 weekly/metric 各 1 次仍遇 1305，详见 P8-KI-01 | 已满足：一次真实 weekly_summary + 一次真实 health_qa 成功；后续仅做 provider 容量重试 |
| P6-KI-02 | 安全措辞过滤仍有残留：“显著偏离/不显著”等近似显著性措辞未被过滤器覆盖 | **未关闭**：P8 新的 health_qa 成功文本未出现该措辞，但正式库旧 `metric_trend` 审计 id 5/6 仍包含“无显著偏离 / 不显著”；P8 没有改 prompt/禁词 | 扩充禁词/prompt（或人工校验）；新输出的真实文本不含近似显著性表述 |
| P6-KI-03 | prompt 版本仍为 `weekly-summary-v1` / `metric-trend-v1` / `health-qa-v1`，新旧 prompt 共用版本号 | **未关闭**：P8 未改 prompt，`/api/v1/ai/status` 仍显示 v1 | 升到 v2 或记录 prompt hash；同步文档/测试/审计；保留旧版本可追溯 |
| P6-KI-04 | `health_insights` 保留 live 调试审计（Phase 7 文档写 10 行） | **已核对并关闭（P8）**：正式库实际有 **11 行** = 3 success（id 5、6 metric_trend；id 11 weekly_summary）+ 8 failed。id 11 生成于 2026-12-17 16:25，早于 P8；P7 的“10 行”计数已过期。P8 未删除任何行；临时库另有 3 条 P8 新审计（1 success health_qa id 1；2 failed weekly/metric id 2、3）。 | 已核对；后续计数以 `GET /api/v1/insights` 或 DB 为准。文档计数已修正为 11 |
| P6-KI-05 | GLM-4.7 默认 thinking 已禁用；provider 1305 属于外部模型容量限制 | **开放（外部依赖）**：P8 复测 health_qa 成功，随后 weekly_summary / metric_trend 立即返回 503 `ai_model_busy`（各一次，未连续压测）。非 AI 功能不受影响；错误返回含 fallback 和 audit id | provider 可用时重试 weekly/metric；当前不阻塞 G8：三种流程历史均有真实成功且 P8 health_qa 新鲜成功 |

**正式库 `health_insights` 当前（P8 结束后）：** 11 行 = 3 success + 8 failed，未删除。**临时 clean 库（P8 测试）：** 3 行 = 1 success（health_qa）+ 2 failed（weekly/metric），保留用于证据。API Key 未入库，只读工具/审计不含原始 XML。

## 2. Phase 8 新记录（均不阻塞 G8，但必须明示）

| ID | 问题 | 影响 | 状态 | 关闭/缓解条件 | 是否阻塞 G8 |
|---|---|---|---|---|---|
| P8-KI-01 | 智谱 provider 容量 1305 仍间歇出现：P8 临时库 health_qa 成功后，紧接着 weekly_summary 和 metric_trend 各 1 次 503 `ai_model_busy`；每次失败都产生 audit row（id 2、3）并返回 fallback | 用户可能在手动生成时看到“模型访问量较大”；不能宣称任何时刻 3 条 AI 流程都可用 | 开放（外部） | 等 provider 容量恢复重试；可换模型；前端已有重试/兜底说明；不连续压测 | 否（有成功审计 + 诚实错误） |
| P8-KI-02 | 大包重复导入仍需完整解析：同一 1.28 GB ZIP（38 MB 压缩）第二次导入耗时 351.5s，`records_inserted=0`、`records_skipped_duplicate=1,950,277`；数据没有污染但重复工作多 | 重复导入体验慢；暂无增量/跳过机制 | 开放 | V2.1 做内容/文件指纹增量导入、异步任务 | 否（正确性已证） |
| P8-KI-03 | 网页上传大文件是**同步**请求且没有进度/后台队列；实际 1.28 GB 包推荐 CLI（Phase 3/8 文档已说明）；小 ZIP/XML API 上传通过 | 大包在浏览器上传可能长时间等待/超时；用户需按指南用 CLI | 开放（与 P8-KI-02 同源） | V2.1 队列 + 进度 + 单写者；CLI 永远可用 | 否 |
| P8-KI-04 | 空数据库 / 刚导入但未 rebuild 时，`/api/v1/assessments/overview` 返回 404 `No assessment snapshot`（series 也 404）；前端 Dashboard 会显示错误态而不是新手引导页 | 新库首次打开 Dashboard 看不到引导；README 要求先导入 + rebuild，但不友好 | 开放（UX） | 前端对 404/no snapshot 给“去导入/运行 rebuild”引导；或后端空快照返回空态；需补测试 | 否（不伪造数据；API 诚实 404） |
| P8-KI-05 | `sleep_inbed` 日指标只覆盖到 2026-08-29（708 天），其他睡眠指标到 2026-12-16；`sleep_inbed` 在 30/90/365 窗口显示 insufficient。原因未在 Phase 8 判定（可能为 Apple Health 导出来源/睡眠阶段变化） | 部分睡眠细分在近期显示数据不足；不伪造；UI 正常显示缺口 | 开放（数据覆盖观察） | 核对原始 XML/HealthKit 中 InBed 是否有近期记录；若上游不再提供则保持说明，不要补 0 | 否（诚实不足，有覆盖说明） |
| P8-KI-06 | V2.0 没有鉴权/多用户隔离、没有 TLS，只能本机 loopback；生产构建仍有 ECharts `MetricChart` chunk ~1.1 MB（>500 kB）警告，视图已懒加载 | 不能公网部署；首屏/图表加载体积可优化 | 开放/按设计限制 | V2.1 鉴权/TLS；ECharts 按需引入；本轮未新增依赖 | 否（部署文档明确限制；构建通过） |

## 3. P8 未列为缺陷的行为

- 重复导入保留第二条 `import_batches` 审计行（count 1→2），但业务数据/分析 digest 完全不变；这是可审计设计。
- AI provider 失败时返回结构化 503（fallback、audit id）且不写成功文本；这是设计降级，不是“AI 结论”。
- 数据不足的指标（vo2max 30d 5/30、sleep partial 等）不显示趋势图/周期比较；这是 G7 的预期行为。
- 原始 XML/GPX/ECG、`data/phi.db`、备份、`.env`、`.venv`、`node_modules`、`dist` 均不应提交；`.gitignore` 与 Phase 8 敏感扫描已核对。
- 问题关闭时不要删除本表历史：在本表更新状态 + commit/证据链接。

## 4. 关闭/证据索引

- Phase 8 全链路与独立验证：[quality_report.md](../reports/phase-08/quality_report.md)、[full_chain_report.md](../reports/phase-08/full_chain_report.md)、[self_review.md](../reports/phase-08/self_review.md)
- 真实 AI 结果：[ai_live.txt](../reports/phase-08/evidence/ai_live.txt)、[ai_live.json](../reports/phase-08/evidence/ai_live.json)、[ai_evidence_prod.txt](../reports/phase-08/evidence/ai_evidence_prod.txt)、[ai_evidence_clean.txt](../reports/phase-08/evidence/ai_evidence_clean.txt)
- Phase 6 旧记录：[Phase 6 live addendum](../reports/phase-06/live_validation_addendum.md)、[Phase 6 质量报告](../reports/phase-06/quality_report.md)
- 修复/重测时请把新命令输出加入 `reports/phase-08/` 并在本表注明日期。
