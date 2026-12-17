# Phase 7 实施计划：Web 前端

- 依据：`docs/V2.0《个人健康系统初步构建》.md` Phase 7（第 677 行起）
- 起始提交：`a032fa5`
- 前置：Phase 6 已获用户确认不阻塞；遗留问题记录在 `docs/known-issues.md`，P7 不再重测 provider。
- 目标：用真实后端 API 完成导航、Dashboard、五个专项评估、长期趋势、AI 洞察与对话、健康档案与数据导入，支持手机布局和加载/空/错误/无权限状态。无后端口径变更时不新增 mock 数据。

## 1. 信息架构与导航

Hash 路由（无新增依赖，兼容 Vite dev/build）：

| 路由 | 页面 | 主要 API |
|---|---|---|
| `#/dashboard`（默认） | Dashboard | `/assessments/overview`, `/imports` |
| `#/assessment/heart` 等 | 五个专项评估（heart/sleep/fitness/activity/vitality） | `/assessments/{dimension}`, `/metrics/{metric}/series`, `/metrics/{metric}/trend` |
| `#/trends` | 长期趋势（metric + window 可切换） | `/metrics`, `/metrics/{metric}/series`, `/metrics/{metric}/trend`, `/metrics/{metric}/baselines` |
| `#/ai` | AI 洞察与对话 | `/ai/status`, `/ai/insights/generate`, `/ai/chat`, `/insights`, `/insights/{id}` |
| `#/profile` | 健康档案与数据导入 | `/metrics`, `/imports`, `/imports/apple-health`, `/system/health` |

- 桌面：固定左侧导航 + 主内容；手机：顶部菜单按钮 + 可折叠导航，内容单列。
- 页面顶部显示数据期间；Dashboard/评估/趋势页始终显示覆盖率与数据不足状态。
- 统一设计：深蓝导航、浅色卡片、状态色（稳定/值得关注/数据不足）；不使用 0–100 健康分。
- window 参数使用 `7/30/90/365`，在 Dashboard、专项评估、趋势页通过 URL query 持久化；切换后重新取 API 数据。

## 2. 页面要点

1. **Dashboard**：整体状态/标签、后端 summary、top changes、五维摘要卡、数据质量（足够/不足数量）、最后数据日期与最后导入时间；点击维度/变化跳转到对应真实页面。
2. **专项评估（5）**：维度状态、后端 summary、标签计数、不足指标提示、成员指标表/卡片；选择单个成员展示真实 API 的 series/trend 曲线与覆盖。数据不足（partial/insufficient）时隐藏汇总趋势图并显示警示，不用 UI 自算结论。
3. **长期趋势**：指标下拉（24 个真实指标，含单位）、7/30/90/365 切换；ECharts 折线图由 `/series` 的 points 生成；显示当前/参考中位数、稳健偏离 z、有效天/覆盖率、数据充分性；不足时显示“未绘制趋势图”而不用稀疏数据画误导图。
4. **AI**：AI status 与隐私说明；手动生成周报/指标解读（传入真实 metric/window）；自然语言提问；洞察历史 success/failed；选中后显示模型、prompt、usage、validation、tool_calls/evidence、结构化 answer。错误显示 code/message/fallback/audit id。无 AI/未配置时禁用生成并展示降级；不伪造 AI 结果。加载页面不主动触发外部模型。
5. **档案与导入**：健康档案（指标可用性、日期范围、样本数、核心指标、数据质量/导入批次）；导入历史；Apple Health ZIP/XML 上传表单（真实 POST `/imports/apple-health`，FormData）；说明大文件走 CLI。导入/接口失败显示错误/批号，成功后刷新列表。无权限状态通过 API 403 呈现。

## 3. 代码结构（预计）

- `frontend/src/api/client.ts`：统一 JSON/上传/错误解码，`ApiError` 含 status/code/message/details。
- `frontend/src/api/healthData.ts`, `ai.ts`, `imports.ts`：类型与 API 函数。
- `frontend/src/router.ts`：hash route/query 解析与 navigate。
- `frontend/src/constants.ts`, `utils/format.ts`, `utils/labels.ts`：window、趋势/充分性标签、单位与时间格式化。
- `frontend/src/components/`：AppShell/Nav、WindowSwitch、TrendTag、StatusPanel、MetricChart、InsightCard、EvidencePanel、ErrorState 等。
- `frontend/src/views/`：DashboardView、DimensionView、TrendsView、AiView、ProfileView。
- 修改 `App.vue`、`style.css`、main.ts（如需要）；保留并复用 `HealthStatus`。
- 不新增运行时依赖（ECharts/Element Plus/Vue 已安装）；不新增后端 schema/表。

## 4. 状态与验收

- loading：骨架/加载标签；empty：空列表/无数据说明；error：明确错误与重试；no-permission：401/403 专用文案。
- 移动端：<= 900px 折叠导航/单列；<= 640px 控件与卡片单列。
- 真实数据：所有指标/趋势/overview/import/AI 数据来自 API；前端不写死健康数值、不构造替代数据。
- 数据不足：隐藏不可靠的趋势图/结论，显示覆盖不足与有效天/最低有效天。
- 测试：Vitest 单元/组件（路由、格式化、API client、关键组件/视图状态）；`pnpm build` / `vue-tsc` 必须通过；后端 131 回归。可选浏览器 smoke 检查 5 类路由和移动视口。
- 文档：`docs/architecture/phase-7-web.md`、`docs/decisions/0007-phase-7-ui.md`、README、`reports/phase-07/quality_report.md`、`self_review.md`、`final_verification.txt`。
- 停留在 G7 自检，不进入 Phase 8。
- 不在 P7 修复 `docs/known-issues.md` 中 P6-KI-01..05（等后续测试窗口）。
