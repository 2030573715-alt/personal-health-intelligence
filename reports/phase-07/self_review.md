# Phase 07 自审核报告

- 阶段：Phase 7（Web 前端）
- 完成时间：2026-12-17（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) Phase 7（第 677 行起）
- 前置提交：`a032fa5`（Phase 6）
- 阶段状态：**Phase 7 完成，G7 自检通过；停在此处等待审核，未进入 Phase 8。**
- 用户决定：Phase 6 的未解决问题保留到后续测试窗口，不阻塞 P7；见 [docs/known-issues.md](../../docs/known-issues.md)。
- 证据/报告：[implementation_plan.md](implementation_plan.md)、[quality_report.md](quality_report.md)、[final_verification.txt](final_verification.txt)、[ui_smoke.txt](ui_smoke.txt)、[ui_state_smoke.txt](ui_state_smoke.txt)、[screenshots/](screenshots/)

## 1. 本阶段目标与完成情况

- 建立整体导航和响应式布局：hash 路由壳、桌面侧栏/移动抽屉、404、content scroll reset、Esc/遮罩关闭。
- Dashboard：真实 overview、summary、数据期间、最后导入、覆盖率、数据质量、重点变化、五维卡片入口。
- 五个专项健康评估页：heart/sleep/fitness/activity/vitality（共享 DimensionView，成员选择、真实 series/trend、数据质量警示）。
- 长期趋势页：24 个真实指标、7/30/90/365 切换、ECharts 真实日值、参考中位数/基线中心、caveat。
- AI 洞察与对话页：AI status、手动 POST 生成、chat、success/failed 历史、模型错误、数据依据、审计。
- 健康档案与数据导入页：指标档案、最后数据日期/导入时间、导入历史、Apple Health ZIP/XML 上传。
- 图表全部来自真实 API points；data sufficiency/caveats 展示；no-permission/loading/empty/error/404 状态。
- 支持手机浏览器布局。
- 未实现 Phase 8；未修改后端 schema/数据；未重测 P6 provider 问题。

## 2. 实际执行命令（摘要）

```bash
cd frontend
pnpm test
pnpm type-check
pnpm build
pnpm dev --host 127.0.0.1 --port 5173
# headless Chrome remote-debug 9222 下：
node reports/phase-07/ui_smoke_cdp.mjs
node reports/phase-07/ui_state_smoke_cdp.mjs
cd ../backend
.venv/bin/pytest
.venv/bin/alembic check
```

- smoke 脚本在 `reports/phase-07/`，把实际返回/断言写入 `ui_smoke.txt`、`ui_state_smoke.txt`，截图写入 `screenshots/`。
- 运行前后 `health_insights` 均 10 行：AI 页面加载不调用模型；未重试 P6 live。
- `pnpm build` 包含 `vue-tsc --noEmit`；另有单独 `pnpm type-check`。

## 3. 变更文件（新增/修改）

- 修改：`frontend/src/App.vue`、`main.ts`、`style.css`、`README.md`；新增 `docs/known-issues.md`。
- 新增 API：`frontend/src/api/{client,types,healthData,ai,imports}.ts` 与 `client.test.ts`。
- 新增路由/常量/工具：`frontend/src/router.ts`、`router.test.ts`、`constants.ts`、`utils/{format,labels}.ts`、`utils/format.test.ts`。
- 新增组件：`components/{PageHeading,WindowSwitch,StatusPill,TrendTag,StatePanel,MetricChart,InsightDetail}.vue`，以及 `WindowSwitch/StatePanel/InsightDetail` 测试。
- 新增页面：`views/{DashboardView,DimensionView,TrendsView,AiView,ProfileView}.vue`。
- 文档：`docs/architecture/phase-7-web.md`、`docs/decisions/0007-phase-7-ui.md`、README；Phase 7 报告与截图。
- 未新增依赖/后端 schema/数据库表；未修改 `backend/app`（只在最后 P6 已提交后未动）、不修改数据。
- 保留 `HealthStatus` 组件并在 Profile 页复用；保留旧 health API 测试。

## 4. 测试结果

| 项目 | 结果 |
|---|---|
| 前端 Vitest | **29 passed**，8 个 test file（Phase 7 新增 24 条） |
| `pnpm type-check` | 通过（vue-tsc --noEmit） |
| `pnpm build` | 通过；views lazy import；初始 app chunk ~89 kB；ECharts chunk ~1.1MB（>500kB 警告，未阻塞） |
| 后端 pytest | **131 passed**（已有 1 个 Starlette httpx 警告） |
| `alembic check` | 无 schema drift |
| headless Chrome 1440 | 所有主要页面可用、无 console error/exception、无横向溢出 |
| headless Chrome 390 | 九个路由全部无横向溢出；抽屉打开、遮罩、滚动锁、导航后关闭；截图 |
| window/metric 切换 | Dashboard 7d、Heart 7d 的真实内容/期间变化；Trends 选 vo2max 后 URL 变化并进入数据不足状态 |
| 数据不足 | vo2max 30d（5/30 < 20）无 canvas、无周期比较结论、显示覆盖/原因；Sleep partial 隐藏维度汇总图，成员图仅用 sufficient 指标 |
| AI 失败 | 历史 #10：模型/错误码/Provider/请求 ID/证据 E1 显示，无回答文本；成功 #6 详情有校验与证据 |
| AI 页面加载 | before/after `health_insights=10`，无外部模型 POST |
| UI states | 403 无权限、空 AI 历史、loading spinner、恢复成功；见 `ui_state_smoke.txt` |
| static fake data/keys | 生产 source grep 无静态健康数值、无 API key |
| UI smoke exceptions/console | `EXCEPTIONS []`，`CONSOLE_ERRORS []` |

## 5. G7 闸门逐项

- [x] 所有主要页面可正常访问：Dashboard、五维、长期趋势、AI、档案导入、404、移动抽屉均实测。
- [x] 图表使用真实后端数据：所有 ECharts 数据来自 `/metrics/{metric}/series`；参考/基线来自 `/trend`；没有 runtime 静态健康数据。
- [x] 时间范围切换有效：Dashboard/Heart 点击 7 天真实更新 URL+内容；Trends 的 7/30/90/365 显示正确；metric query 可切换。
- [x] 单位、时间、趋势标签一致：共享 `unitLabel`/`trendLabel`/`formatDateTime`；naive UTC 转本地；指标与图表一致；已通过真实浏览器 smoke。
- [x] 数据不足时不显示误导性图表或结论：vo2max 不足无 canvas、无周期比较，带最低项/有效天原因；Sleep partial 明确警示且不聚合。
- [x] 手机与桌面浏览器布局可用：1440/390均无横向溢出；移动抽屉、遮罩、滚动锁；截图与 DOM 检查。
- [x] AI 页面展示模型错误和数据依据：失败历史 #10 展示 model error/provider/audit；成功 #6 展示 model/prompt/usage/validation/tool/evidence/citations/gaps/JSON。
- [x] 不存在仅靠静态假数据冒充已完成接口的页面：扫描无静态健康值/假 data；所有页从 API 取数据；loading/error/empty 不伪装成功。

**G7 结论：通过。** 用户明确允许保留 P6 遗留问题并不阻塞 P7；P7 自身未发现阻塞项。停在此处等待审核。

## 6. 未解决问题/限制

- P6：`docs/known-issues.md` 中 P6-KI-01..05 全部保留（weekly/health_qa live provider 1305、显著性措辞、prompt 版本、10 行调试审计、thinking/1305）。P7 未重测，未关闭。
- P7 非阻塞限制：未实际上传真实 Apple 文件；browser smoke 需手动启动 Vite + Chrome remote-debug；没有真实 auth 系统（401/403 UI 已用拦截和单测验证）；未做 SSR；ECharts chunk >500kB（已有 lazy chunk，未进一步按需拆库）；聊天历史/自动调度未在 P7 做。
- 未进入 Phase 8；没有新增依赖/schema/数据表。

## 7. 方向一致性检查

- 真实数据：API 驱动，无静态健康数值或假成功数据：**是**。
- 无 0–100 健康分/诊断/因果结论：**是**；UI 不计算结论，只显示后端 deterministic assessment、trend label、caveat；AI 页面展示后端校验结果。
- 数据不足诚实展示（隐藏图表、显示覆盖/最低要求原因）：**是**。
- 不向前端/资源泄露 API key：**是**（frontend grep 无 key；未读取 key，本地 .env 不提交）。
- 移动/桌面可用、错误/空/无权限状态：**是**。
- 用户明确 P6 问题不阻塞 P7：已记录并保留；**是**。
- 是否暂停等待审核：**是**；未进入 Phase 8。

## 8. 下一阶段建议

- 审核通过后再进入 Phase 8 全链路测试与交付；先处理用户允许保留的 P6 live/weekly/health_qa 测试和 prompt 版本审计，再做 AI smoke（provider 可用时，避免 1305 连续压测）。
- 若要提高前端性能，可把 ECharts 改为按需 `echarts/core` 组件注册，降低 MetricChart chunk。
