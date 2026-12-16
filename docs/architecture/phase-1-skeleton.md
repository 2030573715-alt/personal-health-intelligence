# Phase 1 骨架架构说明

> 历史文档：Phase 1 完成时没有数据库。Phase 2 数据层见 [phase-2-data-layer.md](phase-2-data-layer.md)。

## 1. 范围

Phase 1 只建立可启动、可测试、可连通的前后端骨架。没有数据库、导入、指标计算、AI 或真实健康数据。

```text
Browser (http://127.0.0.1:5173)
  │  Vite dev server / /api proxy
  ▼
FastAPI (http://127.0.0.1:8000)
  ├── GET /api/v1/system/health
  ├── core.config / logging / errors
  └── schemas.system
```

## 2. 后端分层

```text
backend/app/
  main.py               # create_app()、CORS、路由、异常处理器
  api/v1/router.py      # v1 路由聚合
  api/v1/system.py      # 健康检查
  core/config.py        # pydantic-settings、环境变量、CORS 解析
  core/logging.py       # 标准库 logging 配置
  core/errors.py        # 统一错误结构
  schemas/system.py     # HealthResponse
```

- 配置只从环境变量 / 项目根 `.env` 读取；不把密钥写进代码。
- `AppError` / HTTP 异常 / 校验异常 / 未处理异常统一返回：

```json
{"error": {"code": "...", "message": "...", "details": null}}
```

- 校验异常不回显用户输入内容。
- 默认不写日志文件，避免敏感日志落盘；日志输出到 stdout。

## 3. 前端结构

```text
frontend/src/
  api/health.ts         # API URL、fetch 封装
  components/HealthStatus.vue
  App.vue
  main.ts
  style.css
```

- `HealthStatus.vue` 挂载时请求 `/api/v1/system/health`，显示 loading / success / error。
- 开发模式使用 Vite `/api` 代理；生产/分离部署使用 `VITE_API_BASE_URL`。
- Element Plus 已选定为 UI 组件库，ECharts 已选定为图表库；Phase 1 仅使用 Element Plus 展示状态卡片。

## 4. 安全与数据边界（当前阶段）

- 不创建 `.env`；`.env.example` 不含真实密钥。
- `.gitignore` 排除 `.venv`、`node_modules`、`.env`、SQLite 数据库、原始健康数据和 GPX。
- 未导入任何健康数据，数据库尚未创建。
- 仅监听 `127.0.0.1`，不暴露公网。
- AI 关闭；Phase 6 才接入智谱 API。

## 5. 后续扩展点

- Phase 2：在 `backend/app/db/`、`models/`、`repositories/` 增加 SQLite 数据层与 Alembic 迁移。
- Phase 3：在 `importers/` 增加 CLI 本地目录导入与 ZIP 上传。
- Phase 4/5：在 `analytics/` 增加日汇总、基线、趋势规则。
- Phase 6：在 `ai/` 增加只读工具层与 GLM 客户端。
- Phase 7：前端增加路由、ECharts 页面与五维评估视图。
