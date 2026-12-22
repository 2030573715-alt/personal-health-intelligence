# 待解决问题 / 已知限制

> 更新时间：2026-12-21（V4.0 前端交互整改 Phase 0–8 完成；V3/V2 记录见下文）
> 本文记录仍未关闭或按设计保留的事项。没有隐瞒失败尝试；关闭项保留历史记录。

<!-- V4-KNOWN-ISSUES:START -->
## V4.0 前端交互整改活跃问题

> 更新时间：2026-12-21；Phase 0–8 完成（9 个提交，`8843941`…`8236009`）。自基线 `2b48968` 起 **backend 改动 0 个文件**。
> 交付见 [implementation_report.md](V4.0/implementation_report.md)；V3/V2 问题保留在本文件下半部分。

| ID | 发现阶段 | 问题 | 状态 | 影响 | 处理/关闭条件 |
|---|---|---|---|---|---|
| V4-KI-01 | Phase 5 | 作息热力图无数据源：因子 `sleep_regularity` 的 `metric` 为 null，后端只给两个标量中位数，无逐日序列 | **开放（非阻塞）** | 指导书 §7.2 的热力图未实现 | 卡片显示空状态并说明原因；后端补逐日入睡/醒来序列即可实现 |
| V4-KI-02 | Phase 5 | 睡眠堆叠四段同色相，实测相邻对比度上限 1.32:1 | **已缓解** | 颜色本身分不开 | 柱宽 ≥6px 时段间加 1px 白色分隔线；窄屏靠图例与 tooltip；ECharts 6.1 按需入口无 `decal`，无法用斜纹 |
| V4-KI-03 | Phase 6B | 「设备变化与可比性」里的指标名是 backend key（`oxygen_saturation` 等） | **开放（非阻塞）** | 读者看到代码而非名称 | 后端该字段只给 key；未擅自翻译 |
| V4-KI-04 | Phase 6B | 导入历史的 `source_kind` 显示 `directory` | **开放（非阻塞）** | 英文值 | 后端原值，未翻译 |
| V4-KI-05 | Phase 7 | `GET /v3/health-record/devices` 实测 2.7 s | **已缓解** | Profile 来源列表、指标页设备说明晚到 | 前端已分层（事实 116 ms 先出）；根因是后端聚合查询 |
| V4-KI-06 | Phase 7 | `current-status` 冷启动约 3 s | **已缓解** | Now 页首屏 | 前端已加骨架（布局跳动 0px）；后端未改 |
| V4-KI-07 | Phase 7 | 未做 CPU 降速测试 | **开放（非阻塞）** | 低性能设备未覆盖 | 本机 headless Chrome 159 未限速 |
| V4-KI-08 | Phase 8 | `MetricDetailView` / `FactorDetailView` 有 44 处原始像素值（间距、圆角、字号），未走设计令牌 | **开放（非阻塞）** | 与令牌体系不完全一致 | 两页是 V3.2 遗留页面，V4.0 未重写。批量替换时脚本破坏了 CSS，已从 HEAD 完整恢复并验证 90 smoke 重新通过 |
| V4-KI-09 | Phase 8 | 评分回归只覆盖 2 组样本（正常完整、部分缺失），极低/极高分与总分边界未覆盖 | **开放（非阻塞）** | 回归验证不完整 | 构造样本需写入合成每日指标，会触碰数据层；需负责人决定是否单独做 |
| V4-KI-10 | Phase 6B | 圆环测试「点选扇区」约 16% 概率失败（`settle()` 只 flush 固定次数，抢在 promise 链完成前断言） | **已关闭** | 会让 CI 变红 | `settle()` 改为有界等待至无 `aria-busy`；修复前 25 次 4 失败，修复后 20 次 0 失败 |
| V4-KI-11 | Phase 8 | smoke 的 Profile 断言在固定 1.5 s 后读取来源列表，而 `devices` 冷启动实测 3.6–5.7 s 才返回，导致「来源全部列出」「记录数一致」两条偶发失败 | **已关闭** | smoke 偶发变红 | 探针改为等 `.source-row` 出现再断言；修复后连续 3 次 90 PASS / 0 FAIL |
| V4-KI-15 | 2026-12-22 | 后端词表校验已按要求放开：AI 回复里出现「诊断」「导致」「引起」「糖尿病」「统计学显著」等词**不再被拒收**，是否成立由读者自行判断 | **开放（按需求实现）** | AI 可能输出关于读者的医学或因果断言，页面不再拦截 | 保留的只有三类：数字必须来自证据、引用编号必须存在、不得回传原始 XML/ECG 或后端密钥。若仍需拦截可恢复词表 |
| V4-KI-14 | 2026-12-22 | AI 设置页可写 API Key，密钥以明文存于 `data/ai_settings.json`（权限 600，已入 `.gitignore`）；本机单用户无鉴权，任何能访问 `127.0.0.1:8000` 的进程都能读取或改写它 | **开放（按需求实现）** | 密钥泄露面从「只有 `.env`」扩大到「本机所有进程」 | 与 `.env` 同级的明文存储，未引入加密或系统钥匙串；若需更强隔离可改用 macOS Keychain |
| V4-KI-13 | 2026-12-22 | `AiView.vue` 的 `<style scoped>` 被写了两遍（提交 `fecd1c3` 引入），整块作用域样式失效：两张生成卡片本该并排却堆叠，历史列表与详情区的样式也全部失效。页面靠全局样式仍可用，所以不易察觉 | **已关闭** | AI 页布局与设计不符 | 去掉重复标签后实测 `.generator-grid` 为 `display: grid`、两列各 529px；已扫描全部 `.vue` 文件，无其它重复标签 |
| V4-KI-12 | 2026-12-22 | 圆环在按下与抬起之间转动，click 被派发到两者的共同祖先（环自身背景），于是这次按压被判成「点了空白」而复位——**按压完全丢失**。连点四段时约三分之一概率发生 | **已关闭** | 快速连点会丢最后一次 | 改为按下即选中（`pointerdown`）；实测「按下扇区 1、抬起时已转到扇区 2」现在选中运动，不再复位。smoke 新增该回归断言，连续 3 次 96 PASS / 0 FAIL |

<!-- V4-KNOWN-ISSUES:END -->

<!-- V3-KNOWN-ISSUES:START -->
## V3.0 升级活跃问题（每 Phase 更新，最终状态）

> 更新时间：2026-12-20；V3.0 Phase 0–8 全部完成（自审核 G0–G8 通过）；V3.2 首页改版完成（等待用户审核）。
> 进度见 [reports/v3/PROGRESS.md](../reports/v3/PROGRESS.md)；V2 已关闭/历史问题保留在本文件下半部分。

| ID | 发现阶段 | 问题 | 最终状态 | 影响 | 处理/关闭条件 |
|---|---|---|---|---|---|
| V3-KI-01 | Phase 0 | 无 V3 四维配置/引擎/API | **已关闭（P2）**：四维评分引擎、4 表迁移、V3 API；回放 overall 68.99/一般；独立 16/16 因子、4/4 维一致；144 backend tests 通过 | 无 | — |
| V3-KI-02 | Phase 0 | V2.1 参考数字与 DB 差异（步数 7,550 vs 7,763.1；RHR 2024 60.1 vs 61.18；不完整年度） | **已解释（P3）**：年度复算/去重报告以 DB 实算为准，年度 API/UI 标 `is_complete_year`/`is_complete`；未照抄旧数字 | 无 | — |
| V3-KI-03 | Phase 0 | V2 五维与 V3 四维 UI/API 并存 | **已关闭（P4–6）**：新导航改为 V3 四维；V3 新页面/新 API；旧 V2 `/assessments/*` 仅保留 legacy 回归，不作为 V3 数据源；旧页面保留代码但不入导航 | 旧书签可能 404（非阻塞） | — |
| V3-KI-04 | Phase 0 | `sleep_inbed` 仅到 2026-08-29；`sleep_total` 按醒来日全部 asleep 可能包含日间睡眠；阶段定义仍需核验 | **开放（非阻塞，数据质量）**：评分使用 30 天中位数并显示 caveat；sleep_structure 为 display_only；未补 0、未伪造 | 睡眠/压力辅助因子的精度与置信度受限 | 后续核对原始睡眠段并冻结口径；改动需升 rule_version/daily 版本 |
| V3-KI-05 | Phase 0 | workout_count 近 90 天无数据（最后 2026-04-15）；SpO2/腕温仅 2026-08 后；VO2max 76 天 | **已处理为数据不足/展示（P2/P6）**：workout_count 排除、不按 0；VO2max display_only；血氧候选未启用；UI 明确 sparse/不足 | exercise 的有效权重覆盖 0.6429（partial），不能称完整评估 | 新数据/后续版本再评估 |
| V3-KI-06 | Phase 0 | 旧 AI 证据工具是 V2 五维 | **已关闭（P7，代码/边界）**：新增只读 `get_v3_scoring`；weekly E1=四维评分、E2=旧趋势；prompt 升 v2；mock/工具/隐私测试通过；AiView/Profile 已适配 | live V3 weekly 失败另见 V3-KI-09 | 保留旧 get_health_assessment 作趋势兼容 |
| V3-KI-07 | Phase 0 | 步数无稳定 sync ID；V2 分钟优先规则需真实核验 | **已核验，规则保留（P3）**：260,144 records / 308,259 minutes，raw 13,873,713→8,205,600.72（-40.86%）；逐日 0 mismatch；rebuild digest 不变；保留审计脚本/样例 | 同组多记录待判定，见 V3-KI-08 | 改动需升 daily 版本并全量回放 |
| V3-KI-08 | Phase 3 | 同来源组内 >1 条记录同分钟的 **55,217** 个分钟桶仍是待判定，当前同组相加未删除 | **开放（数据质量审计标记，非阻塞）** | 可能仍有少量同组重复，不能声称逐条完全确证 | 后续用元数据/同步 ID 更细审计；不改原数据；若改规则需升版本 |
| V3-KI-09 | Phase 7 | **V3.0 weekly_summary 真实 live 返回 502 `ai_invalid_output`**（audit id 12, prompt weekly-summary-v2, usage 5343, finish stop）；未采用/未展示回答；V2 旧 success id5/6/11 仍是 V2 证据 | **开放（AI live，非阻塞）**：失败已安全降级；mock 全流程与数值校验通过；没有伪造 V3 AI 成功 | 不能宣称 V3 AI 线上生成已验证；health_insights 12 行=3 success + 9 failed | 检查模型输出/精简 V3 证据（prompt 4810 tokens）后重试 weekly；再测 health_qa；成功且 validation passed 才关闭 |
| V3-KI-10 | Phase 4–6 | `MetricDetailView` chunk 1,125.19 kB（ECharts 整包）；`/v3/health-record/devices` 全表 group by ~2.47s；无自动 E2E/CI；无鉴权（本机 loopback，延续 V2 限制） | **开放（性能/工程）** | 首次加载/设备页较慢；公网不可用（设计限制） | V3.1：ECharts 按需、设备摘要缓存、Playwright/CI、鉴权 |
| V3-KI-11 | Phase 7 | 压力维度主观打卡只有默认关闭 UI 占位，无记录/持久化接口；metric_trend 只有 V2 trend 证据，尚未加 V3 factor E3；压力维度组合因子复用恢复/行为信号 | **开放（V3.0 预留/范围）** | 压力仅辅助推断，未包含主观数据；metric_trend 的 V3 证据较弱 | V3.1 需用户确认隐私授权并实现主观打卡；扩展 metric_trend 证据 |
| V3-KI-12 | V3.2 | 首页四维圆环未实现演示中的 3D 视图（本次为可选加分项）；圆环固定四维；入场动画依赖 `IntersectionObserver`（不支持时直接呈现终态）；「数据不足」灰色虚线扇区只有单测覆盖，真实数据四维均有分故未在页面出现 | **开放（V3.2 范围/非阻塞）** | 首页为 Flat 圆环；缺维度的灰扇区未经真实数据目视确认 | 如需 3D 再开一轮；真实出现缺维度时人工复核灰扇区与环心文案 |
<!-- V3-KNOWN-ISSUES:END -->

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
