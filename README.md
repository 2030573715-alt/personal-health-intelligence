# Personal Health Intelligence (PHI)

个人健康智能分析系统 V2.0，按 V2.0《个人健康系统初步构建》分阶段构建。当前只完成到 **Phase 1：项目骨架与工程规范**。

- 项目根：`personal-health-intelligence/`
- 当前阶段：Phase 1（骨架、健康检查、配置、日志、异常处理、前后端连通）
- 首期数据源：Apple Health 导出包；原始数据**不复制进仓库**
- AI：默认关闭；Phase 6 才会配置智谱 API

## 当前已完成

- FastAPI 后端：`/api/v1/system/health`
- 统一错误结构、日志、配置与环境变量模板
- Vue 3 + TypeScript + Vite 前端，展示后端健康状态
- 后端 pytest 与前端 Vitest 基础测试
- 项目 Git 仓库、`.gitignore`、基础目录与文档

> Phase 1 没有数据库、导入、每日指标、趋势评估、AI 或完整前端页面；这些属于后续阶段。

## 目录

```text
backend/
  app/
    api/v1/          # /api/v1 路由
    core/            # 配置、日志、异常
    schemas/         # Pydantic schema
  tests/
frontend/
  src/
    api/             # 后端请求
    components/      # 健康状态组件
data/
  raw/               # 原始健康数据：不提交（仅 .gitkeep）
  processed/         # 处理结果：不提交（仅 .gitkeep）
docs/                # 架构、决策、任务书
reports/phase-00/    # Phase 0 审计
reports/phase-01/    # Phase 1 自审核与证据
```

## 环境要求

- macOS / arm64（当前开发机）
- Python 3.12.7（系统 Anaconda；项目使用 `backend/.venv`）
- Node 24 + pnpm 12（当前开发机）
- SQLite 3.45（Phase 2 起使用）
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

## 前端启动

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://127.0.0.1:5173>。开发模式下 Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。若后端部署在别处，可在 `frontend/.env` 设置 `VITE_API_BASE_URL`（参考 `frontend/.env.example`）。

## 测试与构建

```bash
# 后端
cd backend
.venv/bin/pytest

# 前端
cd frontend
pnpm test
pnpm build
```

说明：`backend/requirements.txt` 为运行时依赖，`requirements-dev.txt` 额外包含测试依赖，`requirements.lock.txt` 为当前环境的完整 `pip freeze`。

## 项目约束

- 不把 `导出.xml`、`export_cda.xml`、GPX、ECG、数据库、`.env`、密钥、虚拟环境或 `node_modules` 提交到 Git。
- 不使用虚构数据作为正式验收依据；Phase 0/1 不使用健康数据作为功能数据。
- 健康指标由后端确定性计算；AI 不计算指标，也不作诊断。
- 默认只监听 `127.0.0.1`；在鉴权设计完成前不暴露公网。
- Apple Watch Series 5 / Series 11 统一分析、保留 source/device 追溯；具体规则在 Phase 3/4 实现。
- 当前阶段不实现 HealthKit/iOS App。

## 相关文档

- [Phase 0 环境审计](reports/phase-00/environment_audit.md)
- [Phase 0 数据包审计](reports/phase-00/data_package_audit.md)
- [Phase 1–8 实施计划](reports/phase-00/implementation_plan.md)
- [Phase 1 自审核](reports/phase-01/self_review.md)
- [架构说明](docs/architecture/phase-1-skeleton.md)
- [技术栈决策](docs/decisions/0001-tech-stack.md)
- [V2.0 任务书](docs/V2.0《个人健康系统初步构建》.md)
