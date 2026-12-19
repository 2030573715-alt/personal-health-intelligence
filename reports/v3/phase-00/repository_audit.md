# V3.0 Phase 0 — 仓库与数据审计

- 日期：2026-12-20
- 基线提交：`1550231 test: complete phase 8 full-chain verification and delivery`（工作区 clean）
- 审计方式：只读代码/数据库；不修改原始导出、不重导入、不改业务代码。

## 1. 仓库与启动

| 项 | 结果 |
|---|---|
| 仓库根 | `personal-health-intelligence/` |
| 分支/提交 | 当前分支 clean，HEAD `1550231`；前序 `0eeb3fd` / `a032fa5` |
| 后端 | FastAPI + SQLAlchemy + SQLite，venv `backend/.venv`；`uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| 前端 | Vue 3 + TS + Vite + ECharts + Element Plus；`pnpm dev --host 127.0.0.1 --port 5173` |
| 环境 | macOS 27.2.1 arm64；Python 3.12.7；Node 24.15.0；pnpm 12.11.2；SQLite 3.45.3 |
| 数据库 | `data/phi.db`（Git 忽略），head `e44b06870772`；WAL 模式 |
| 测试基线 | `backend/.venv/bin/pytest` = **131 passed / 1 warning**；`pnpm test` = **29 passed**；type-check/build 通过（Phase 8 记录） |
| 原始数据 | `~/Downloads/apple_health_export/`（只读，1.28 GB）；不复制/不修改 |
| 依赖 | 无新增 V3 依赖；未安装/未改 lock |

## 2. 现有模块结构（保留复用）

```text
backend/app/
  api/v1/{system,metrics,assessments,imports,insights,ai}.py
  analytics/{daily_metrics,baselines,assessments,assessment_rules,metrics,queries,cli}.py
  importers/ (Apple Health ZIP/XML, idempotent source_hash)
  ai/ (Zhipu client, six read-only tools, validation, audit)
  db/backup.py; db/migrations/ (e44b06870772)
  models/ (10 tables); repositories/; schemas/
frontend/src/
  App.vue, router.ts, constants.ts, style.css
  views/{Dashboard,Dimension,Trends,Ai,Profile}View.vue
  components/{MetricChart,WindowSwitch,StatePanel,InsightDetail,...}.vue
  api/{client,healthData,ai,imports,types}.ts
```

## 3. 可复用 / 必须变化

- **保留**：导入管线、source_hash 幂等、原始数据、daily_metrics、health_baselines、V2 趋势证据（作为 legacy）、AI 客户端/校验/审计边界、备份工具、现有 API client 和基础组件。
- **新增**：`analytics/scoring` 配置与引擎、V3 评分快照表、四维 API、首页当前状态、长期趋势卡片 API、覆盖率/设备 API、新视图与四瓣花。
- **调整**：导航和路由改为 V3 四维；AI Evidence Builder / 工具说明适配 V3 评分；健康档案增加版本/覆盖/设备。
- **退役（不删除）**：V2 五维导航/视图及旧 `/api/v1/assessments/*` 端点保留为 legacy/回归参考，不再作为 V3 页面数据源；V3 使用独立 `/api/v1/v3/*` 路由，避免破坏 V2 回归。
- **不修改**：`health_samples` 原始样本、导入批次、原始 XML、数据库迁移旧表结构。

## 4. G0 相关结论

- 工作区 clean；Git 状态明确。
- 数据库、真实数据范围和 V2.1 覆盖数字已核对，差异列入 `data_audit.md`。
- 步数去重风险已定位：当前 V2 已按分钟来源优先级去重；不是原始求和；待 Phase 3 用真实重叠样本再验证。
- 新旧五维/四维冲突：V2 `health_assessments` 的 heart/sleep/fitness/activity/vitality 与 V3 recovery/stress/behavior/exercise 不兼容；迁移方案见 `migration_plan.md`。
