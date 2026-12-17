# Phase 7 Web 前端架构

- 范围：`frontend/`；后端 API 与数据表未改动。
- 目标：在浏览器中查看真实健康数据评估、长期趋势、AI 洞察与健康档案，并支持导入新数据。
- 相关：[Phase 7 自审核](../../reports/phase-07/self_review.md)、[前端决策](../decisions/0007-phase-7-ui.md)、[待解决问题](../known-issues.md)。

## 1. 页面与路由

无新增路由依赖，使用 hash 路由；默认 `#/dashboard`。Vite dev 与 production build 均不需要服务器重写规则。

| 路由 | 页面 | 读取的真实接口 |
|---|---|---|
| `#/dashboard?window=30` | Dashboard | `GET /assessments/overview`、`GET /metrics`、`GET /imports` |
| `#/assessment/heart|sleep|fitness|activity|vitality?window=30` | 五个专项评估 | `GET /assessments/{dimension}`、`GET /metrics`、`GET /metrics/{metric}/series`、`GET /metrics/{metric}/trend` |
| `#/trends?metric=heart_rate&window=30` | 长期趋势 | `GET /metrics`、`GET /metrics/{metric}/series`、`GET /metrics/{metric}/trend` |
| `#/ai` | AI 洞察与对话 | `GET /ai/status`、`GET /metrics`、`GET /insights`、`GET /insights/{id}`、`POST /ai/insights/generate`、`POST /ai/chat`（仅用户点击） |
| `#/profile` | 健康档案与数据导入 | `GET /metrics`、`GET /imports`、`POST /imports/apple-health`、`GET /system/health` |

- 桌面为固定左侧导航 + 内容；<=900px 为顶部菜单按钮 + 抽屉导航，背景遮罩，Esc/链接点击关闭。
- 页面解析无效或未知路由显示 404 页面，不制造数据页面。
- window 只能在 7/30/90/365 中，写入 URL query，切换时重新请求真实数据；非法值回退到 30。
- 五个专项页共享 `DimensionView`；成员选择使用 metric query，便于直接定位。
- header 一律通过 `formatDateTime` 将后端 naive UTC 时间转本地时间；日期、单位、趋势标签有共享映射。

## 2. 前端分层

- `src/api/client.ts`：统一 `fetch`、URL/query 序列化、JSON 上传（FormData）、`ApiError{status,code,message,details}`、401/403 `isPermissionError`、网络错误。
- `src/api/types.ts`：按后端 Pydantic schema 的 TS 接口（metric/series/trend/overview/import/insight/AI）。
- `src/api/healthData.ts`、`ai.ts`、`imports.ts`：真实 API 函数；无 mock 数据。
- `src/router.ts`：`parseHash/buildHash/useRoute/navigate`；window 用 `normalizeWindow`。
- `src/constants.ts`：window 标签、五个维度（code/label/描述/成员名）以及 metric→dimension 映射。
- `src/utils/format.ts`：数字/单位/百分比/本地时间/字节/延迟格式化；`parseBackendDateTime` 对无时区的后端时间补 UTC。
- `src/utils/labels.ts`：trend/status/sufficiency/direction/insight/import 标签和 tone。
- `src/components/`：`PageHeading`、`WindowSwitch`、`StatusPill`、`TrendTag`、`StatePanel`、`MetricChart`、`InsightDetail`，并保留原 `HealthStatus`。
- `src/views/`：`DashboardView`、`DimensionView`、`TrendsView`、`AiView`、`ProfileView`。
- `src/App.vue`：应用 shell、导航、路由组件、404；视图通过动态 `import()` 懒加载。

## 3. 页面行为与数据不足策略

### Dashboard

- 大卡展示总体状态/趋势标签、后端 summary、数据期间、最后导入时间。
- 指标覆盖 = `data_quality.sufficient_metrics / total_metrics`；显示充分/不足/关注数量和缺失指标警告。
- 重点变化链接到 `/trends`；五维卡片链接到对应专项页；`caveats` 保留。
- 当前窗口数据不足的指标不产生前端结论；后端 summary 原样展示。

### 专项评估

- 显示维度状态、后端 summary、标签计数、关注/不足指标、成员卡片。
- 若 dimension `data_sufficiency != sufficient`，显示“本维度有数据不足的指标，不绘制维度汇总趋势图”；不构造汇总结论。
- 单个成员被选中后请求系列/趋势；仅当 `series.sufficient && trend.data_sufficiency == sufficient && trend_label != insufficient_data` 时才渲染 ECharts。
- 不足时显示“不绘制趋势图”的说明、有效天/最低要求/reason；不展示伪造或补零的曲线。
- 可切换 7/30/90/365；真实窗口改变数据期间；图表 markLine 标出参考周期中位数和个人基线中心。

### 长期趋势

- 指标下拉来自 `/metrics`（24 个真实指标，含单位转换显示）；`#/trends?metric=&window=` 可切换。
- 数据不足（如 `vo2max` 30 天有效 5/30，最低 20）时隐藏图表和周期比较结论，仅展示覆盖/不足原因。
- 数据充分时，ECharts 使用 `/series` 的真实日值 points，并叠加 `/trend` 的参考中位数/基线中心。
- 显示当前/参考中位数、稳健偏离 z、有效天、样本数、规则版本、数据充分性。

### AI 洞察与对话

- 页面加载只读 `/ai/status`、`/metrics`、`/insights`；不会自动调用模型；已用实际 smoke 证明加载前后 `health_insights` 仍为 10 行。
- 用户点击“生成周报/指标解读”或“发送问题”才发 POST；每次错误显示 code/message/fallback/audit id（来自 `ApiError.details`）。
- 历史包含 success/failed；失败行显示错误信息/错误码/provider code，不保留陈旧回答。
- 成功详情显示模型、prompt 版本、usage、latency、validation、tool_calls、evidence E 编号、结构化 claims/citations、data_gaps 与完整审计 JSON（可折叠）。
- 所有校验/数字依据仍由现有后端 AI 安全层完成；前端不重新生成、不篡改 AI 文本。
- `status.enabled=false/configured=false` 时生成/问答按钮禁用并显示 fallback；历史仍可读。

### 健康档案与数据导入

- 指标清单、日期范围、最后数据日期、最后导入时间、有效天/样本数与后端 API 对应。
- 显示导入历史（批次/文件/状态/开始完成/读取/新增/跳过/错误摘要）。
- 上传表单 `input type=file accept=.zip,.xml` 通过 `FormData` 调真实 `POST /api/v1/imports/apple-health`；成功后显示批次记录数并刷新档案/历史。
- 大文件提示使用 CLI；不做虚构进度条。保留 `HealthStatus` 的实时后端连接检查。

## 4. 状态、错误与权限

- 加载：`StatePanel kind=loading`（spinner）在异步区域占用占位，不显示假数据。
- 空：无指标/无洞察/无评估时显示明确空状态；AI 空历史提示如何触发。
- 错误：HTTP 错误解码为 `ApiError` 后展示错误信息与重试按钮；网络错误有安全文案。
- 无权限：401/403 显示“无权访问此数据”专用状态（`StatePanel`）；API client 单测 + 浏览器网络拦截 smoke 验证。
- 未知路由 404；后端/数据不足状态不崩溃。
- 浏览器无控制台异常；`scrollWidth == innerWidth` 在 1440px 和 390px 所有主要页面通过。

## 5. 真实数据与无 mock 原则

- 所有指标、趋势、overview、import、AI 历史数据来自后端；runtime source 不包含真实健康数值样例或假数据。
- `src/**` 的 mock/fixture 只出现在 `.test.ts` 中；Phase 6 provider 假数据在 `backend/tests`，不影响生产。
- ECharts 折线图只由后端 `points` 和 `evidence_json` 值渲染；不存在静态图表数据。

## 6. 测试与证据

- 前端 Vitest：**29 条通过**（Phase 7 新增 24 条）；覆盖 API client、格式/时区、路由/常量、WindowSwitch、StatePanel、InsightDetail。
- `pnpm type-check`、`pnpm build` 通过；页面 lazy import 后 ECharts 独立 chunk（约 1.1 MB，构建有 >500kB 提示，不阻塞），初始 app chunk 约 89 kB。
- headless Chrome 159 + CDP 实测：桌面 1440 / 手机 390；所有五个维度/趋势/档案/AI 等主要页面；无横向溢出、无 console error/exception；截图在 `reports/phase-07/screenshots/`，文本证据：`reports/phase-07/ui_smoke.txt`、`ui_state_smoke.txt`。
- 浏览器状态 smoke 用 `fetch` 拦截验证了 403 无权限、AI 空历史、加载状态与恢复；不修改真实数据库。
- 当前 P6 遗留问题见 [docs/known-issues.md](../known-issues.md)，本阶段未重测 provider 1305；不阻塞 P7。

## 7. 边界与未实现

- 未实现 Phase 8 全链路验收/交付包；未增加用户登录/权限系统（当前仅对 API 401/403 作 UI 状态）；无自动健康评分。
- 未做聊天历史持久化 UI、自动周报调度、上传断点续传/进度流、SSR；由后续阶段决定。
- 未实际上传真实 Apple Health 文件（避免改变正式数据）；上传 API 函数与 FormData 请求已单测，后端导入接口已有既有测试。
- 未在本阶段重测 Phase 6 的 weekly/health_qa live；P6 待解决问题保留。
