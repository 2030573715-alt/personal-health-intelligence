# V3.0 Phase 0 — API / UI / 模块盘点

## 1. 后端 API（现有 /api/v1）

| 路由 | 现状 | V3 处理 |
|---|---|---|
| GET /system/health | 健康检查 | 保留 |
| GET /metrics; /metrics/{metric}/series; /baselines; /trend | 24 指标、序列/基线/V2 trend | 保留（序列/基线复用于下钻）；V2 trend 仅 legacy/对照 |
| GET /assessments/overview; /assessments/{dimension} | V2 五维（heart/sleep/fitness/activity/vitality）+ overall | 保留 legacy 回归；V3 新 `/v3/*` 四维 |
| GET /imports; /imports/{id}; POST /imports/apple-health | 导入/上传 | 保留；健康档案适配 |
| GET /insights; /insights/{id} | AI 审计 | 保留；Phase 7 适配展示 |
| POST /ai/insights/generate; POST /ai/chat; GET /ai/status | AI 周报/metric_trend/问答 | 保留；Phase 7 适配 V3 evidence |
| GET /docs, OpenAPI | FastAPI | 保留 |

## 2. 前端页面 / 组件

- `App.vue`：侧栏 + 移动抽屉 + 顶栏；当前导航为健康总览/长期趋势/AI/档案 + 五维（heart…vitality）。
- 视图：`DashboardView`（V2 总览）、`DimensionView`（五维专项）、`TrendsView`（指标选择器 + 单图）、`AiView`（AI 历史/Q&A）、`ProfileView`（档案/导入）。
- 组件：`MetricChart`（ECharts）、`WindowSwitch`、`StatePanel`、`StatusPill`、`TrendTag`、`InsightDetail`、`PageHeading`、`HealthStatus`。
- API：`api/client.ts`、`api/healthData.ts`、`api/ai.ts`、`api/imports.ts`、`api/types.ts`、router/format/labels/constants；8 个前端测试文件 29 tests。
- 视觉：浅色为主，已有 responsive/抽屉/加载/错误/权限/空态；无四瓣花、无液态玻璃卡、无系统性深色主题。

## 3. 可复用与新增组件规划

| 模块 | 复用/新增 |
|---|---|
| 首页 | 新增 CurrentStatusView + HealthFlower.vue + ScoreBadge.vue + GlassCard.vue + TrendMiniChart.vue |
| 四维详情 | 新增 DimensionDetailView.vue + FactorScoreCard.vue；复用 StatePanel/WindowSwitch/MetricChart |
| 指标下钻 | 新增 FactorDetailView/抽屉；复用 MetricChart（series + baseline 带 + 设备标记）
| 长期趋势卡片墙 | 新增 LongevityView.vue + TrendMiniChart |
| AI | 复用 AiView/InsightDetail；适配 V3 文案/证据 |
| 健康档案 | 复用 ProfileView 导入/档案，增加覆盖/设备/版本区 |
| 样式 | 扩展 style.css：CSS 变量、glass、深色媒体查询、reduced-motion、focus 可见 |

## 4. 旧五维 → 新四维映射

| V3 维度 | 权重 | 来源（V2 维度/指标） |
|---|---:|---|
| 基础生命体征与恢复 recovery | 40% | V2 heart + sleep 的 HRV/RHR/呼吸/睡眠总时长/睡眠结构/腕温/血氧部分 |
| 运动与体能 exercise | 30% | V2 fitness + activity 的 steps/exercise_time/workout_count/active_energy/walking_speed/vo2max |
| 日常行为与生活环境 behavior | 20% | V2 activity 的 stand_hours + 新作息规律性；环境/耳机暴露/日照/基础能量为条件展示 |
| 心理与压力状态 stress | 10% | HRV+RHR、睡眠恢复、活动变化的辅助组合信号（复用前三维因子） |

旧 V2 `health_assessments` 不参与 V3 算分；只能作为趋势证据。新旧并存须由新 API/新 UI 切换，不能改旧表字段含义。

## 5. 测试覆盖现状

- 后端 131：导入、schema/迁移、daily、baselines、V2 assessments/API、AI（mock/fake）、backup。
- 前端 29：router/format/window/state/insight etc.；无四瓣花、无 V3 评分、无新卡片墙测试。
- 新 V3 需要：因子/维度/总分/缺失/评级/规则版本/重算/边界、新 API、HealthFlower 可访问性、首页/详情/趋势 smoke、主题/移动测试。
