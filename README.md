# Personal Health Intelligence (PHI)

个人健康智能分析系统 V2.0，按 V2.0《个人健康系统初步构建》分阶段构建。当前完成到 **Phase 3：Apple Health 数据导入与清洗**。

- 项目根：`personal-health-intelligence/`
- 当前阶段：Phase 3（已完成，待审核；Apple Health 导入与清洗）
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
- Phase 3 导入：Apple Health 目录 CLI 导入 + ZIP/XML API 上传；流式 XML、规范化、source_hash 幂等、分块事务、失败清理、ZIP 安全校验
- 实际数据包：1,950,277 条 `health_samples`、65 条 `workouts`、857 条 `activity_summaries`、55 条 `source_assets`
- 重复导入同一数据包：`records_inserted=0`、`records_skipped_duplicate=1,950,277`
- Phase 3 测试：后端共 49 条（含 Phase 1/2 回归）
- 当前本地 `data/phi.db` 约 1.2 GB（含真实导入数据；Git 忽略，仅本地）

> Phase 3 已完成真实数据导入；尚未做每日指标汇总、个人基线、趋势/异常评估或 AI。没有完整前端导入/分析页面。

## 目录

```text
backend/
  app/
    api/v1/          # /api/v1 路由
    core/            # 配置、日志、异常
    db/              # Base、Session、Alembic 迁移、备份
    importers/       # Apple Health 解析、导入、CLI
    models/          # SQLAlchemy 模型
    repositories/    # Repository/DAO
    schemas/         # Pydantic schema
  tests/             # Phase 1/2/3 测试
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
reports/phase-03/    # Phase 3 自审核、导入报告与证据
```

## 环境要求

- macOS / arm64（当前开发机）
- Python 3.12.7（系统 Anaconda；项目使用 `backend/.venv`）
- Node 24 + pnpm 12（当前开发机）
- SQLite 3.45（Phase 2–3 已使用）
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
- 本地 `data/phi.db` 已执行迁移并导入真实数据（1,950,277 条 `health_samples`，约 1.2 GB）。
- 数据模型：[docs/data-model/schema.md](docs/data-model/schema.md)
- 备份与恢复：[docs/data-model/backup-restore.md](docs/data-model/backup-restore.md)
- 默认 URL：`sqlite:///../data/phi.db`（相对 `backend/` 工作目录）。
- 日常备份：`cd backend && .venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db ../data/backups/phi-$(date +%Y%m%d-%H%M%S).db`

## Apple Health 导入（Phase 3）

实际数据包导入（只读原文件；推荐 CLI；1.28 GB 包、约 7.6 分钟）：

```bash
cd backend
.venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export
```

- 也支持 ZIP / 单 XML；CLI 与 `POST /api/v1/imports/apple-health`（multipart `file`）共用同一导入管线。
- 批次列表：`GET /api/v1/imports?limit=20&offset=0`；批次详情：`GET /api/v1/imports/{id}`。
- 实际第一次导入：**1,950,277** 条 `health_samples`（42 类）、**65** 条 `workouts`、**857** 条 `activity_summaries`、**55** 条 `source_assets`；`records_skipped_nested=3`、`records_failed=0`。
- 同一包重复导入：`records_inserted=0`、`records_skipped_duplicate=1,950,277`；Workout/ActivitySummary/source_assets 也均为 0 新插入。
- source_assets：主 XML 1、CDA 1、ECG CSV 11、GPX 42；55 个 sha256 与 Phase 0 manifest 一致。
- HRV 逐跳不落库（4,256 条 HRV 记录 / 234,051 beats 只做 summary 计数）；CDA 不解析；ECG/GPX 不解析为样本。
- 详见 [导入说明](docs/import/apple-health.md) 与 [实际导入数据质量报告](reports/phase-03/import_report.md)。

## 前端启动

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://127.0.0.1:5173>。开发模式下 Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。若后端部署在别处，可在 `frontend/.env` 设置 `VITE_API_BASE_URL`（参考 `frontend/.env.example`）。

## 测试与构建

```bash
# 后端（Phase 1 + Phase 2 + Phase 3）
cd backend
.venv/bin/pytest

# 前端
cd frontend
pnpm test
pnpm build
```

说明：`backend/requirements.txt` 为运行时依赖，`requirements-dev.txt` 额外包含测试依赖，`requirements.lock.txt` 为当前环境的完整 `pip freeze`。Phase 3 新增 `lxml==6.2.1`（流式 XML 解析），其余依赖未变。

## 项目约束

- 不把 `导出.xml`、`export_cda.xml`、GPX、ECG、数据库、`.env`、密钥、虚拟环境或 `node_modules` 提交到 Git。
- 不使用虚构数据作为正式验收依据；Phase 0–2 不使用健康数据作为功能数据；Phase 3 正式验收使用真实数据包。
- 健康指标由后端确定性计算；AI 不计算指标，也不作诊断。
- 默认只监听 `127.0.0.1`；在鉴权设计完成前不暴露公网。
- Apple Watch Series 5 / Series 11 统一分析、保留 source/device 追溯；导入已完成，合并/汇总规则在 Phase 4 实现。
- 当前阶段不实现 HealthKit/iOS App。

## 相关文档

- [Phase 0 环境审计](reports/phase-00/environment_audit.md)
- [Phase 0 数据包审计](reports/phase-00/data_package_audit.md)
- [Phase 1–8 实施计划](reports/phase-00/implementation_plan.md)
- [Phase 1 自审核](reports/phase-01/self_review.md)
- [Phase 2 自审核](reports/phase-02/self_review.md)
- [Phase 3 自审核](reports/phase-03/self_review.md)
- [Phase 3 实际导入报告](reports/phase-03/import_report.md)
- [Apple Health 导入说明](docs/import/apple-health.md)
- [Phase 1 架构说明](docs/architecture/phase-1-skeleton.md)
- [Phase 2 数据层架构](docs/architecture/phase-2-data-layer.md)
- [数据模型](docs/data-model/schema.md)
- [备份与恢复](docs/data-model/backup-restore.md)
- [技术栈决策](docs/decisions/0001-tech-stack.md)
- [数据库与幂等决策](docs/decisions/0002-database-schema.md)
- [导入与 source_hash 决策](docs/decisions/0003-import-design.md)
- [V2.0 任务书](docs/V2.0《个人健康系统初步构建》.md)
