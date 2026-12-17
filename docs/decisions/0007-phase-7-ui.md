# 0007 Phase 7 Web 前端决策

- 日期：2026-12-17
- 状态：已接受（Phase 7 基线）
- 相关：[Phase 7 Web 架构](../architecture/phase-7-web.md)

## 决策

1. **hash 路由**：保持纯 Vue 3 + Vite，不新增 vue-router 依赖；页面路径 `#/dashboard`、`#/assessment/{dimension}`、`#/trends`、`#/ai`、`#/profile`，query 携带 window/metric。后端不新增路由或 schema。
2. **真实数据优先**：新增 typed API 层直接调用现有 `/metrics`、`/assessments`、`/series`、`/imports`、`/ai/*`、`/insights`；生产 runtime 不写死健康数值。类型与后端 schema 对齐。
3. **统一状态组件**：`StatePanel` 负责 loading/empty/error/401/403 无权限；API client `ApiError` 解析后端 `error{code,message,details}` 和 FastAPI detail；每个页面有重试。
4. **数据不足必显式**：`data_sufficiency != sufficient` 或 `trend_label == insufficient_data` 时隐藏聚合/趋势图、隐藏周期比较结论并显示有效天/要求/reason；不补零、不伪造图表。AI 页面继续显示后端 `data_gaps`。
5. **ECharts 仅渲染真实 point**：长期趋势与专项成员图用 `/series` 的真实日值 points；参考中位数/基线中心来自 `/trend` evidence。图表组件懒加载，初始 JS 与图表库 chunk 分离。
6. **响应式 shell**：>900px 固定侧栏；<=900px 顶部菜单 + 抽屉 + 遮罩 + 滚动锁定；<=640px 卡片单列/表格允许横向滚动。使用共享 CSS 变量、统一单位/趋势标签/时间格式。
7. **AI 页面不自动调用**：页面加载只读；生成/问答只在用户点击时 POST。失败请求显示 code/fallback/audit id，失败历史保留可查看；成功详情展示模型/提示词/usage/validation/工具/evidence。P6 已知 provider 1305 未在 P7 重测（`docs/known-issues.md`）。
8. **档案/导入使用真实接口**：`GET /metrics` + `GET /imports` + `GET /system/health`；上传通过 FormData 到 `POST /imports/apple-health`，仅显示真实返回，不模拟进度。
9. **依赖/优化**：无新增依赖；移除可避免的 Element Plus 全局插件注册（`HealthStatus` 仍按需导入需要的组件），视图 `defineAsyncComponent` 懒加载；保留完整 Element Plus CSS（后续可优化）。
10. **验收范围**：自动化 Vitest/type-check/build + 真实 API 的 headless Chrome CDP smoke（1440/390、所有主要路由、window/metric 切换、数据不足、AI 失败详情、状态 smoke）。人工 live 模型 provider 限制仍记录为 P6 待解决问题，不阻塞 P7。

## 理由

- 已有 API/评估/审计已经由 Phase 4–6 测试覆盖；P7 的职责是把真实接口变成可访问、可切换、诚实呈现数据质量的前端，而不是新造数据。
- Hash 路由和既有依赖避免引入构建/部署复杂度；typed client + 统一状态组件使错误与权限状态一致。
- 数据不足隐藏趋势比较、只显示覆盖/原因，是 G7 的关键语义约束。
- P6 provider 遗留问题记录在案，用户已明确不阻塞 P7。
