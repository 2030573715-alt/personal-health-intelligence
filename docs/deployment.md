# 部署与运维指南（V2.0 MVP，本地单用户）

本文面向**另一位开发者**或本机维护者，提供从空仓库到可访问前端、可恢复数据库的步骤。V2.0 只支持本机单用户、loopback 访问；没有登录鉴权、没有 TLS、没有 Docker/云部署。**在完成鉴权设计前，不要把 `0.0.0.0` / 端口转发暴露到公网。**

- 当前验证环境：macOS 27.2.1（arm64）、Python 3.12.7、Node 24.15.0、pnpm 12.11.2、SQLite 3.45.3。
- 相关文档：[README](../README.md)、[Apple Health 导入](import/apple-health.md)、[备份恢复](data-model/backup-restore.md)、[用户操作指南](user-guide.md)、[Phase 8 自审核](../reports/phase-08/self_review.md)。

## 1. 组件与目录

| 组件 | 技术 | 默认地址/文件 |
|---|---|---|
| 后端 API | FastAPI + Uvicorn，SQLAlchemy/SQLite | `http://127.0.0.1:8000`，`/api/v1` |
| 前端 | Vue 3 + TypeScript + Vite + ECharts | `http://127.0.0.1:5173` |
| 数据库 | SQLite WAL，Alembic 迁移 `e44b06870772` | `data/phi.db`（Git 忽略） |
| 配置 | 根目录 `.env`（Git 忽略） | 模板 `.env.example` |
| 原始数据 | Apple Health `导出.xml` 目录/ZIP/XML | 只读；不入库原文、不提交 |
| 分析结果 | `daily_metrics` / `health_baselines` / `health_assessments` | 由 `app.analytics.cli rebuild` 重建 |
| AI | 智谱 OpenAI 兼容接口（可选） | 仅后端使用 Key；默认关闭 |

项目结构见 [README](../README.md)。原始数据、数据库、备份、`.env`、`.venv`、`node_modules`、`dist` 均在 `.gitignore`；**不要强制 add**。

## 2. 首次安装（从空环境开始）

```bash
cd personal-health-intelligence

# 后端
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt

# 前端
cd frontend
pnpm install
cd ..
```

配置：

```bash
cp .env.example .env
chmod 600 .env
# 编辑 .env；首次验证可保持 AI_ENABLED=false，不要填真实 Key
```

**V3.0 备注**：`backend/.venv/bin/python -m app.analytics.cli rebuild` 现在会同时重建 daily_metrics、旧 V2 趋势（legacy）和 V3 四维评分快照；也可单独 `... app.analytics.cli score`。迁移 head 为 `351c8772c130`（新增 assessment_runs / dimension_assessments / factor_assessments / scoring_rule_versions）。新页面路由见 README，V3 API 前缀 `/api/v1/v3`。V3.0 已改导航到四维，旧五维 API 仍保留用于回归。

关键环境变量（均为后端专用，除 `VITE_API_BASE_URL` 外不要放进 `frontend/.env`）：

| 变量 | 默认/说明 |
|---|---|
| `DATABASE_URL` | `sqlite:///../data/phi.db`，相对 `backend/` 工作目录；不要提交数据库 |
| `CORS_ORIGINS` | 默认允许 `http://127.0.0.1:5173,http://localhost:5173` |
| `AI_ENABLED` | 默认 `false`；仅用户主动请求时才会调用模型 |
| `ZHIPU_API_KEY` | 仅后端 `.env`，真实 Key 不要写进命令历史、README、日志、报告或截图 |
| `ZHIPU_MODEL` | 由账户可用模型决定，例如 `glm-4.7-flash`；不要硬编码到代码 |
| `AI_THINKING` | 默认 `disabled`（GLM-4.7 默认开启 thinking，会耗尽输出额度） |
| `AI_REQUEST_TIMEOUT` / `AI_MAX_RETRIES` / `AI_RATE_LIMIT_PER_MINUTE` | 默认 60s / 2 / 6，按需调整 |

初始化数据库：

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/alembic current     # 期望 351c8772c130 (V3.0 head)
.venv/bin/alembic check       # 期望 No new upgrade operations detected.
cd ..
```

`data/phi.db` 是 Git 忽略的本地文件；换个环境需要自行迁移并导入原始数据。

## 3. 首次导入与重建

把 iPhone「健康」导出包（含 `导出.xml` 的目录或解压后的 ZIP/XML）放在本机，**不要复制进仓库、不要提交**：

```bash
cd backend
# 1) 大型导出（实际包约 1.28 GB）：推荐目录/ZIP 用 CLI，耗时约 7–8 分钟
.venv/bin/python -m app.importers.cli import /path/to/apple_health_export

# 或单个 ZIP/XML
.venv/bin/python -m app.importers.cli import /path/to/apple_health_export.zip

# 2) 导入成功后重建确定性分析：daily + baseline + assessment
.venv/bin/python -m app.analytics.cli rebuild
```

- 导入是同步的、幂等的（`source_hash` 唯一）；同一个包第二次导入会出现 `records_inserted=0` 和全量 `records_skipped_duplicate`，不会污染数据。
- 失败批次会保留 `import_batches` 审计行并清理该批次子行；查看 `GET /api/v1/imports`。
- 小于几十 MB 的 ZIP/XML 可在前端「健康档案 → 导入 Apple Health」上传（`POST /api/v1/imports/apple-health`，同步处理）。1.28 GB 真实包请走 CLI，避免浏览器超时。
- 如果只想在已有数据库刷新评估：`.venv/bin/python -m app.analytics.cli assess`（不会重建 daily/baseline）。
- 导入/分析失败时的完整错误见终端和 `import_batches.error_summary`；不要用静态假数据填充页面。

## 4. 启动与验证（开发模式，推荐本机使用）

终端 1：

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

终端 2：

```bash
cd frontend
pnpm dev --host 127.0.0.1 --port 5173
```

验证：

```bash
curl -sS http://127.0.0.1:8000/api/v1/system/health
curl -sS http://127.0.0.1:8000/api/v1/metrics | python3 -c 'import json,sys; print(json.load(sys.stdin)["total"])'
curl -sS 'http://127.0.0.1:8000/api/v1/assessments/overview?window=30' | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["overall_status"], len(d["dimensions"]), len(d["metric_results"]))'
# 浏览器打开
open http://127.0.0.1:5173/#/dashboard
```

- Vite 开发服务器把 `/api` 代理到 `127.0.0.1:8000`（见 `frontend/vite.config.ts`）。
- 前端 API 文档（Swagger）在 <http://127.0.0.1:8000/docs>，仅本地开发。
- 前端只有 hash 路由（`#/dashboard` 等），静态服务器不需要重写所有路径。
- **停止**：在各自终端按 `Ctrl-C`。SQLite 重启后数据仍在；无需手工清 WAL。

## 5. 本地「预构建」运行（可选）

Vite 开发模式足够本机使用。若要验证生产构建，在构建时注入 API 绝对地址，并仍使用 5173 端口（默认 CORS 白名单）：

```bash
cd frontend
VITE_API_BASE_URL=http://127.0.0.1:8000 pnpm build
pnpm preview --host 127.0.0.1 --port 5173
```

- 前端静态文件在 `frontend/dist/`（Git 忽略）。后端仍需按第 4 节启动。
- 注意 `VITE_API_BASE_URL` 是**构建时**变量，改地址后必须重新 `pnpm build`。
- 不要把构建产物或 `dist` 提交；不要给后端加 `--workers`（SQLite 单用户、导入同步，保持单进程）。

## 6. 数据备份、恢复与升级

### 6.1 在线备份（服务运行中也可）

```bash
cd backend
mkdir -p ../data/backups
STAMP=$(date +%Y%m%d-%H%M%S)
.venv/bin/python -m app.db.backup backup \
  sqlite:///../data/phi.db "../data/backups/phi-${STAMP}.db"
sqlite3 ../data/backups/phi-${STAMP}.db "PRAGMA integrity_check;"
```

不要用普通 `cp` 复制 WAL 模式正在写的数据库；使用 SQLite backup API（上面的命令）或先停服务。备份含健康数据：只留本机、权限收紧、绝不提交。

### 6.2 恢复（先停后端）

```bash
cd backend
# 1) 停后端/Vite/导入任务；确认无连接
lsof ../data/phi.db || true
# 2) 再备份当前库作为回滚点（可选但推荐）
.venv/bin/python -m app.db.backup backup sqlite:///../data/phi.db ../data/backups/phi-before-restore-$(date +%Y%m%d-%H%M%S).db
# 3) 恢复
.venv/bin/python -m app.db.backup restore \
  ../data/backups/phi-YYYYMMDD-HHMMSS.db sqlite:///../data/phi.db
# 4) 验证
sqlite3 ../data/phi.db "PRAGMA integrity_check;"
.venv/bin/alembic current
```

恢复后启动后端，检查 `/api/v1/system/health`、`GET /api/v1/imports` 的关键计数与页面。Phase 8 已在一个完整导入库上实际执行过备份→删除数据→恢复→digest/计数一致，也对正式库先在线备份再实际执行 restore 并核对 counts/digest 一致；详见 [备份恢复报告](../reports/phase-08/backup_restore_report.md)。

### 6.3 升级（代码或迁移）

```bash
git pull --ff-only
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
cd frontend && pnpm install && pnpm build && cd ..
cd backend && .venv/bin/alembic upgrade head && .venv/bin/python -m app.analytics.cli rebuild
```

升级前先备份；`alembic check` 应无漂移；重建会替换 daily/baseline/assessment 结果（当前版本 `daily-v1` / `baseline-median-iqr-v1` / `trend-v1`）。如果改了算法或阈值，必须先升版本号并保留旧结果说明。

## 7. 安全与隐私检查表

- 默认只监听 `127.0.0.1`；没有用户登录/权限系统，**不要公网暴露**。
- `ZHIPU_API_KEY` 只放后端 `.env`（已 `.gitignore`）；不写进前端、README、日志、截图、报告、提交历史。
- 不要把 `data/phi.db`、`data/backups/`、`data/raw/`、导出 XML/GPX/ECG、`.env`、`.venv`、`node_modules`、`dist` 加入 Git。
- AI 调用默认关闭；仅在用户主动点击生成/提问时才发出，后端只发送结构化统计/证据，不发送原始 XML、GPS、ECG 或设备唯一标识。关闭 AI 不影响指标、基线和趋势。
- 备份、截图和导出的报告都属于敏感健康数据：按本机个人数据管理，不要上传公共网盘/Issue/PR。
- 依赖安装后可用 `backend/.venv/bin/python -m pip check` 验证环境；不要在没有审阅的情况下更新大版本依赖。

## 8. 故障排查

| 现象 | 排查 |
|---|---|
| `curl 127.0.0.1:8000` 连不上 | 后端是否启动、端口是否被占用：`lsof -nP -iTCP:8000 -sTCP:LISTEN` |
| 页面“无法连接后端” | 后端地址/端口、`frontend/.env` 的 `VITE_API_BASE_URL`（为空则走 Vite `/api` 代理）、后端 CORS 是否包含页面 origin |
| 首次启动报缺表/迁移 | `cd backend && .venv/bin/alembic upgrade head && .venv/bin/alembic current` |
| 导入后仪表盘无数据 | 是否运行过 `.venv/bin/python -m app.analytics.cli rebuild`；查看 `/api/v1/imports` 的 `status` 与 `error_summary` |
| 导入很慢/浏览器超时 | 大型包改用 CLI（同步导入约 7–8 分钟）；不要在导入中刷新/关闭终端 |
| AI 返回 503 `ai_model_busy` / 1305 | provider 限流，不是数据丢失；稍后重试或换模型；`GET /api/v1/ai/status` 查看 enabled/configured（绝不显示 Key） |
| AI 503 `ai_disabled` / `ai_not_configured` | 检查 `.env` 的 `AI_ENABLED`、`ZHIPU_API_KEY`、`ZHIPU_MODEL`；非 AI 功能仍可用 |
| SQLite busy | 不要同时跑多个导入/重建；关闭其他连接后重试；可能需要重启后端释放连接 |
| 日期/单位看起来不对 | 后端存储 UTC，前端按本地时区显示；单位由 `GET /api/v1/metrics` 定义；不要自行补零/改单位 |
| 需要回滚 | 用第 6.2 节恢复备份；恢复前备份当前库 |

## 9. 本地检查命令（Phase 8 已验证）

```bash
cd backend && .venv/bin/pytest          # 131 passed
cd frontend && pnpm test                 # 29 passed
cd frontend && pnpm type-check && pnpm build
```

Phase 8 的完整端到端、独立抽样、边界、备份恢复与浏览器证据见 [reports/phase-08/quality_report.md](../reports/phase-08/quality_report.md) 与 [self_review.md](../reports/phase-08/self_review.md)。这些脚本会创建 `/tmp/phi-phase8` 临时库，不会修改原始导出或正式数据；复跑前请阅读报告中的环境前置。
