# Personal Health Intelligence (PHI)

个人健康智能分析系统 V2.0，按 V2.0《个人健康系统初步构建》分阶段构建。当前完成到 **Phase 2：SQLite 数据层与迁移**。

- 项目根：`personal-health-intelligence/`
- 当前阶段：Phase 2（已完成，待审核；SQLite 数据层、Alembic 迁移、Repository/DAO、备份恢复）
- 首期数据源：Apple Health 导出包；原始数据**不复制进仓库**
- AI：默认关闭；Phase 6 才会配置智谱 API

## 当前已完成

- FastAPI 后端：`/api/v1/system/health`
- 统一错误结构、日志、配置与环境变量模板
- Vue 3 + TypeScript + Vite 前端，展示后端健康状态
- 后端 pytest 与前端 Vitest 基础测试
- 项目 Git 仓库、`.gitignore`、基础目录与文档
- SQLite 数据层：10 张业务表（`health_samples`、`workouts`、`activity_summaries`、`source_assets`、`daily_metrics`、`health_baselines`、`health_assessments`、`health_insights`、`import_batches`、`sync_state`）
- Alembic 初始迁移 `e44b06870772`；空库可从零迁移
- Repository/DAO 层、幂等/批量写入、事务回滚、WAL/外键、备份恢复工具
- Phase 2 测试（后端共 32 条，包含 Phase 1 的 8 条）

> Phase 2 只建立数据层；没有 Apple Health 导入、每日指标计算、趋势评估、AI 或完整前端页面。本地数据库已迁移但为空。

## 目录

```text
backend/
  app/
    api/v1/          # /api/v1 路由
    core/            # 配置、日志、异常
    db/              # Base、Session、Alembic 迁移、备份
    models/          # SQLAlchemy 模型
    repositories/    # Repository/DAO
    schemas/         # Pydantic schema
  tests/             # Phase 1/2 测试
frontend/
  src/
    api/             # 后端请求
    components/      # 健康状态组件
data/
  raw/               # 原始健康数据：不提交（仅 .gitkeep）
  processed/         # 处理结果：不提交（仅 .gitkeep）
  backups/           # SQLite 备份：不提交（Git 忽略）
docs/                # 架构、决策、数据模型、任务书
reports/phase-00/    # Phase 0 审计
reports/phase-01/    # Phase 1 自审核与证据
reports/phase-02/    # Phase 2 自审核与证据
```

## 环境要求

- macOS / arm64（当前开发机）
- Python 3.12.7（系统 Anaconda；项目使用 `backend/.venv`）
- Node 24 + pnpm 12（当前开发机）
- SQLite 3.45（Phase 2 已使用）
- 不需要 GPU；AI Key 暂不需要

## 后端启动

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

（可选）在项目根复制环境变量模板；不复制也能使用默认值启动。`.env` 已被 `.gitignore` 忽略：

```bash
cd ..
cp .env.example .env
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

验证：

```bash
curl -sS http://127.0.0.1:8000/api/v1/system/health
```

API 文档（仅本地开发）：<http://127.0.0.1:8000/docs>。

## 数据库迁移

在 `backend/` 下执行（默认数据库为项目 `data/phi.db`，Git 忽略）：

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
```

- 迁移环境：`backend/app/db/migrations/`；配置：`backend/alembic.ini`。
- 当前 head：`e44b06870772`（initial schema）。
- 本地 `data/phi.db` 已执行迁移，当前 10 张业务表均为空。
- 数据模型：[docs/data-model/schema.md](docs/data-model/schema.md)
- 备份与恢复：[docs/data-model/backup-restore.md](docs/data-model/backup-restore.md)
- 默认 URL：`sqlite:///../data/phi.db`（相对 `backend/` 工作目录）。
- 日常备份：`cd backend && .venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db ../data/backups/phi-$(date +%Y%m%d-%H%M%S).db`

## 前端启动

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://127.0.0.1:5173>。开发模式下 Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。若后端部署在别处，可在 `frontend/.env` 设置 `VITE_API_BASE_URL`（参考 `frontend/.env.example`）。

## 测试与构建

```bash
# 后端（Phase 1 + Phase 2）
cd backend
.venv/bin/pytest

# 前端
cd frontend
pnpm test
pnpm build
```

说明：`backend/requirements.txt` 为运行时依赖，`requirements-dev.txt` 额外包含测试依赖，`requirements.lock.txt` 为当前环境的完整 `pip freeze`。Phase 2 没有新增第三方依赖。

## 项目约束

- 不把 `导出.xml`、`export_cda.xml`、GPX、ECG、数据库、`.env`、密钥、虚拟环境或 `node_modules` 提交到 Git。
- 不使用虚构数据作为正式验收依据；Phase 0–2 不使用健康数据作为功能数据。
- 健康指标由后端确定性计算；AI 不计算指标，也不作诊断。
- 默认只监听 `127.0.0.1`；在鉴权设计完成前不暴露公网。
- Apple Watch Series 5 / Series 11 统一分析、保留 source/device 追溯；具体规则在 Phase 3/4 实现。
- 当前阶段不实现 HealthKit/iOS App。

## 相关文档

- [Phase 0 环境审计](reports/phase-00/environment_audit.md)
- [Phase 0 数据包审计](reports/phase-00/data_package_audit.md)
- [Phase 1–8 实施计划](reports/phase-00/implementation_plan.md)
- [Phase 1 自审核](reports/phase-01/self_review.md)
- [Phase 2 自审核](reports/phase-02/self_review.md)
- [Phase 1 架构说明](docs/architecture/phase-1-skeleton.md)
- [Phase 2 数据层架构](docs/architecture/phase-2-data-layer.md)
- [数据模型](docs/data-model/schema.md)
- [备份与恢复](docs/data-model/backup-restore.md)
- [技术栈决策](docs/decisions/0001-tech-stack.md)
- [数据库与幂等决策](docs/decisions/0002-database-schema.md)
- [V2.0 任务书](docs/V2.0《个人健康系统初步构建》.md)
