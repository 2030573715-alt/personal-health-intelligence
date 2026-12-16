# 0001 技术栈与工程起点

- 日期：2026-12-16
- 状态：已接受（Phase 1 基线）

## 背景

Phase 0 审计确认：本机为 macOS arm64、16 GB 内存；系统 Python 3.12.7 已有 SQLAlchemy/Pandas/NumPy 等，Node 24.15 与 pnpm 12 可用；当前工作区没有 PHI 项目，且不是 Git 仓库。

## 决定

1. 项目根使用 `personal-health-intelligence/`。
2. 后端使用 Python 3.12.7 + `backend/.venv`（不污染 Anaconda base）。
3. 后端框架 FastAPI，配置 pydantic-settings，数据库 SQLite（Phase 2 起），迁移 Alembic。
4. 前端使用 Vue 3 + TypeScript + Vite，包管理器 pnpm。
5. UI 选定 Element Plus，图表选定 ECharts。
6. 前后端通过 `/api/v1` JSON API 通信；前端开发模式使用 Vite proxy。
7. AI 默认关闭；模型 ID/Base URL/Key 只通过后端环境变量配置。
8. Git 仓库在项目根初始化；`.gitignore` 先排除敏感数据、数据库、虚拟环境、依赖和密钥。

## 不采用的方案

- 不在当前工作区根直接建 `backend/`/`frontend/`，避免与无关项目混杂。
- 不把原始健康数据复制到仓库。
- 不在 Phase 1 安装或调用智谱 SDK；Phase 6 再配置。
- 不在 Phase 1 实现 iOS/HealthKit。
- 不采用多租户、Docker Compose、PostgreSQL 或复杂 Agent 架构。

## 后果

- Phase 1 可在不依赖 AI/数据的情况下验证工程骨架。
- Phase 2–8 可在同一目录结构上增量扩展。
- 环境依赖必须通过 `requirements.txt` 与 `pnpm-lock.yaml` 固定。
