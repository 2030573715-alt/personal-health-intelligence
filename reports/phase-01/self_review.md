# Phase 01 自审核报告

- 阶段：Phase 1（项目骨架与工程规范）
- 完成时间：2026-12-16 23:40（Asia/Shanghai）
- 依据：[V2.0《个人健康系统初步构建》](../../docs/V2.0《个人健康系统初步构建》.md)
- Git：已初始化 `main`；Phase 0 基线提交 `a46cdeb`；本报告与 Phase 1 变更随后提交
- 阶段状态：**Phase 1 完成，G1 自检通过；停在此处等待审核，未进入 Phase 2**

---

## 1. 本阶段目标

- 目标：
  1. 建立前后端目录结构。
  2. 建立 FastAPI 应用与 `/api/v1/system/health`。
  3. 建立 Vue 3 + TypeScript + Vite 前端。
  4. 配置统一环境变量模板 `.env.example`。
  5. 建立日志、异常处理、配置管理。
  6. 建立后端 Pytest 与前端基础测试。
  7. 建立 README，说明启动、测试和配置。
  8. 确保前端不包含密钥。
- 实际完成：
  - 建立 `backend/`、`frontend/`、`data/`、`docs/`、`reports/` 骨架；后端预留 `db/models/repositories/services/importers/analytics/ai` 目录。
  - FastAPI 健康检查、配置、日志、统一错误结构已实现并通过测试。
  - Vue 3 + TypeScript + Vite 前端已实现，展示后端健康状态；Element Plus 状态卡片可用。
  - 后端 8 个测试、前端 5 个测试通过；`vue-tsc`、`vite build` 通过。
  - 后端、前端均实际启动；Vite 代理、CORS、/docs 和浏览器渲染已验证。
  - Git 已初始化，`.gitignore` 已验证排除 `.venv`、`node_modules`、`.env`、数据库和原始健康数据。
  - **没有**创建数据库、导入数据、实现 Phase 2–8 功能；没有配置 AI Key。

---

## 2. 依赖版本

### 2.1 后端：Python 3.12.7 + `backend/.venv`

解释器：`/Users/a1-6/anaconda3/bin/python3`（3.12.7）；虚拟环境：`backend/.venv`。

| 直接依赖 | 版本 | 用途 |
|---|---|---|
| FastAPI | 0.168.1 | API |
| Uvicorn | 0.58.0（`[standard]`） | ASGI server；含 uvloop 0.24.0、watchfiles 1.3.0、websockets 17.4、httptools 0.9.0、PyYAML 6.0.5 |
| pydantic-settings | 2.16.4 | 环境配置 |
| Pydantic | 2.14.4（传递依赖） | 配置/响应模型 |
| Starlette | 1.10.0（传递依赖） | FastAPI 底层 |
| SQLAlchemy | 2.1.10 | Phase 2 使用 |
| Alembic | 1.20.1 | Phase 2 迁移 |
| python-multipart | 0.0.34 | Phase 3 上传预留 |
| pytest | 9.2.0 | 后端测试 |
| httpx | 0.29.0 | TestClient 依赖 |

- `pip check`：`No broken requirements found.`
- `requirements.txt`：运行时直接依赖；`requirements-dev.txt`：测试依赖；`requirements.lock.txt`：完整 `pip freeze` 锁定。
- 实际执行 `pip install -r requirements-dev.txt` 成功（依赖已满足）。
- 说明：安装的 FastAPI/Starlette 组合提示 TestClient 使用 `httpx` 有弃用警告（见第 8 节），不影响测试通过。

### 2.2 前端：Node 24.15.0 + pnpm 12.11.2

| 依赖 | 版本 | 用途 |
|---|---|---|
| Vue | 3.5.47 | 前端框架 |
| Element Plus | 2.14.9 | UI 组件 |
| ECharts | 6.1.0 | Phase 7 图表（当前已选型、未使用） |
| Vite | 8.4.4 | 构建/开发服务器 |
| @vitejs/plugin-vue | 6.1.1 | Vue 插件 |
| TypeScript | 6.0.3 | 类型检查 |
| vue-tsc | 3.4.1 | Vue 类型检查 |
| Vitest | 5.1.2 | 前端测试 |
| jsdom | 31.3.0 | 测试 DOM |
| @vue/test-utils | 2.6.0 | 组件测试 |
| @types/node | 26.6.12 | Node 类型 |

- `package.json` 设置 `"packageManager": "pnpm@12.11.2"`；`pnpm-lock.yaml` 已提交。
- `pnpm install --frozen-lockfile`：通过；`pnpm peers check`：`No peer dependency issues found`。
- 依赖决策记录：初次安装解析到 TypeScript 7.0.2，但 `@volar/typescript@2.4.33` 要求 TypeScript `<7`，`pnpm peers check` 报 unmet peer。随后降级为 **TypeScript 6.0.3**，peer 检查恢复通过，类型检查/构建通过。该调整已记录在 `package.json` 与 lockfile 中。

---

## 3. 变更文件清单

### 3.1 Git / 根目录

| 文件 | 变更内容 | 类型 |
|---|---|---|
| `.gitignore` | 排除 virtualenv、node_modules、dist、`.env`、数据库、健康原始数据、GPX、日志、macOS 文件 | Phase 0 基线提交中已加入；Phase 1 使用 |
| `.env.example` | 后端环境变量模板；AI 默认关闭，Key 为空 | 新增 |
| `README.md` | 启动、测试、配置、数据边界、Phase 1 状态 | 新增 |
| `data/raw/.gitkeep` | 原始数据目录占位（目录内容被忽略） | 新增 |
| `data/processed/.gitkeep` | 处理数据目录占位（目录内容被忽略） | 新增 |

### 3.2 后端

| 文件 | 变更内容 | 类型 |
|---|---|---|
| `backend/.venv/` | Python 3.12.7 虚拟环境（Git 忽略） | 新增（不提交） |
| `backend/requirements.txt` | 运行时直接依赖固定版本 | 新增 |
| `backend/requirements-dev.txt` | 测试依赖 | 新增 |
| `backend/requirements.lock.txt` | `pip freeze` 完整锁定 | 新增 |
| `backend/pytest.ini` | pytest 路径与参数 | 新增 |
| `backend/app/main.py` | `create_app()`、CORS、路由、异常处理、日志 | 新增 |
| `backend/app/api/v1/router.py` | `/api/v1` 路由聚合 | 新增 |
| `backend/app/api/v1/system.py` | `GET /api/v1/system/health` | 新增 |
| `backend/app/core/config.py` | pydantic-settings 配置 | 新增 |
| `backend/app/core/logging.py` | 标准库 logging 配置 | 新增 |
| `backend/app/core/errors.py` | `AppError` 与统一错误处理 | 新增 |
| `backend/app/schemas/system.py` | `HealthResponse` | 新增 |
| `backend/app/{db,models,repositories,services,importers,analytics,ai}/__init__.py` | 后续阶段模块占位 | 新增 |
| `backend/tests/conftest.py` | TestClient fixture | 新增 |
| `backend/tests/test_system.py` | 健康检查测试 | 新增 |
| `backend/tests/test_errors.py` | 404/AppError/422/500 错误结构测试 | 新增 |
| `backend/tests/test_config.py` | 默认配置、CORS 解析、缓存测试 | 新增 |

### 3.3 前端

| 文件 | 变更内容 | 类型 |
|---|---|---|
| `frontend/package.json` | 脚本、依赖、packageManager | 新增 |
| `frontend/pnpm-lock.yaml` | 精确依赖锁定 | 新增 |
| `frontend/tsconfig.json` | TS 严格模式配置 | 新增 |
| `frontend/vite.config.ts` | Vite + Vue 插件 + `/api` 代理 | 新增 |
| `frontend/vitest.config.ts` | Vitest jsdom 环境 | 新增 |
| `frontend/index.html` | 页面入口 | 新增 |
| `frontend/.env.example` | `VITE_API_BASE_URL` 模板 | 新增 |
| `frontend/src/main.ts` | Vue/Element Plus 启动 | 新增 |
| `frontend/src/App.vue` | 页面骨架 | 新增 |
| `frontend/src/style.css` | 全局样式 | 新增 |
| `frontend/src/env.d.ts` | Vite/Vue 类型声明 | 新增 |
| `frontend/src/api/health.ts` | 健康检查 API 封装 | 新增 |
| `frontend/src/api/health.test.ts` | API 封装测试（3） | 新增 |
| `frontend/src/components/HealthStatus.vue` | 健康状态卡片 | 新增 |
| `frontend/src/components/HealthStatus.test.ts` | 组件测试（2） | 新增 |
| `frontend/src/{views,router,stores,types}/.gitkeep` | 后续页面/路由/store/类型目录占位 | 新增 |

### 3.4 文档

| 文件 | 变更内容 | 类型 |
|---|---|---|
| `docs/architecture/phase-1-skeleton.md` | Phase 1 架构、请求流、边界与扩展点 | 新增 |
| `docs/decisions/0001-tech-stack.md` | 技术栈选择与不采用方案记录 | 新增 |

### 3.5 证据文件（`reports/phase-01/`）

- `backend_install.txt`、`frontend_install*.txt`、`frontend_frozen_install.txt`、`frontend_versions.txt`：依赖安装与版本证据。
- `backend_pytest.txt`、`frontend_test.txt`、`frontend_typecheck.txt`、`frontend_build.txt`、`frontend_peers.txt`、`backend_compileall.txt`：测试/构建证据。
- `backend_startup_single.txt`、`backend_cors_headers.txt`、`backend_startup_with_env.txt`、`backend_health_with_env.json`：后端启动、CORS、/docs、`.env` 加载证据。
- `startup_verification.txt`、`backend_startup_final.txt`、`frontend_startup_final.txt`、`backend_health_final.json`、`frontend_proxy_health_final.json`、`frontend_index_final.html`、`chrome_stderr_final.txt`：前后端联合启动、代理、浏览器渲染证据。
- `frontend_startup_readme_command.txt`：README 中 `pnpm dev` 原命令验证。
- `final_verification.txt`：后端/前端最终联合验证输出。
- `git_hygiene_check.txt`：`.env` 不存在、无原始数据/数据库、敏感路径忽略、无密钥模式扫描证据。

### 3.6 Git

- 初始化：`git init -b main`（在项目根）。
- 已提交 Phase 0 基线：`a46cdeb chore: add phase 0 audit baseline and gitignore`。
- Phase 1 变更与本报告随后提交；不包含 `.venv`、`node_modules`、`dist`、`.env`、数据库或原始数据。

---

## 4. 实际执行命令

主要命令（以下为实际执行过的关键命令）：

```bash
# 初始化项目目录与 Git
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence
git init -b main
mkdir -p backend/app/api/v1 backend/app/core backend/app/schemas backend/tests \
  frontend/src/api frontend/src/components docs/architecture docs/decisions \
  data/raw data/processed
# 写入 .gitignore、.env.example、README、文档、前后端源码和测试
git add .gitignore "docs/V2.0《个人健康系统初步构建》.md" reports/phase-00
git commit -m "chore: add phase 0 audit baseline and gitignore"

# 后端虚拟环境与依赖
/Users/a1-6/anaconda3/bin/python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/pip install fastapi 'uvicorn[standard]' pydantic-settings \
  sqlalchemy alembic python-multipart pytest httpx

# 前端依赖
cd frontend
pnpm add vue element-plus echarts
pnpm add -D vite @vitejs/plugin-vue typescript vue-tsc vitest jsdom \
  @vue/test-utils @types/node
# 初次 peer 检查发现 TypeScript 7 不满足 @volar 的 <7 约束
pnpm add -D typescript@6.0.3
pnpm peers check
pnpm install --frozen-lockfile

# 后端测试
cd ../backend
.venv/bin/python -V
.venv/bin/pip check
.venv/bin/pytest
.venv/bin/python -m compileall -q app tests

# 前端测试/类型检查/构建
cd ../frontend
pnpm test
pnpm type-check
pnpm build

# 后端启动（联合验证用）
cd ../backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# 前端启动（README 原命令）
cd ../frontend
pnpm dev

# 健康检查/代理/浏览器渲染验证
curl -sS http://127.0.0.1:8000/api/v1/system/health
curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:5173/
curl -sS http://127.0.0.1:5173/api/v1/system/health
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new --disable-gpu --no-sandbox \
  --user-data-dir=/tmp/phi-chrome-profile --virtual-time-budget=6000 \
  --dump-dom http://127.0.0.1:5173/

# .env 模板加载验证（随后删除 .env，避免残留）
cp .env.example .env
# 启动后端并 curl /api/v1/system/health
rm -f .env

# 最终联合验证
backend/.venv/bin/python -m pip check
backend/.venv/bin/pip install -r backend/requirements-dev.txt
(cd backend && .venv/bin/pytest)
(cd frontend && pnpm install --frozen-lockfile)
(cd frontend && pnpm peers check)
(cd frontend && pnpm test)
(cd frontend && pnpm type-check)
(cd frontend && pnpm build)
```

---

## 5. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| 后端 pytest | **8 passed**（1 个 Starlette TestClient 弃用警告） | `backend_pytest.txt` |
| 前端 Vitest | **2 files / 5 tests passed** | `frontend_test.txt` |
| 前端类型检查 | 通过（`vue-tsc --noEmit` 无错误） | `frontend_typecheck.txt` |
| 前端生产构建 | 通过；`dist` 生成；有 >500 kB chunk 提示 | `frontend_build.txt` |
| 前端 peer 检查 | `No peer dependency issues found` | `frontend_peers.txt` |
| 前端 frozen install | 通过 | `frontend_frozen_install.txt` |
| 后端 `pip check` | `No broken requirements found.` | `final_verification.txt` |
| 后端 `compileall` | 通过 | `backend_compileall.txt` |
| 后端 requirements-dev 安装 | 通过（依赖已满足） | `final_verification.txt` |
| 原始健康数据导入 | 未执行（Phase 3 才做） | 无数据库/无导入代码 |

测试覆盖：

- 后端：健康检查响应结构；默认配置安全值（AI 默认关闭、CORS 默认值）；CORS 字符串解析；设置缓存；404 统一错误；`AppError` 统一错误；422 校验错误不回显输入；500 未处理异常不泄露异常消息。
- 前端：健康检查 URL 构建（含尾部斜杠）；成功请求；非 200 抛错；组件成功状态渲染；组件网络错误状态渲染。

---

## 6. 前后端启动验证

### 6.1 后端启动

实际启动命令（README 命令）：

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

验证结果：

```text
BACKEND_READY=1
http_status=200
{"status":"ok","service":"Personal Health Intelligence","version":"0.1.0","environment":"development","time":"2026-12-16T15:40:35.009952Z"}
```

- `GET /api/v1/system/health` → 200，响应字段正确。
- `/docs` → 200（早期启动日志 `backend_startup_single.txt` 记录）。
- CORS：带 `Origin: http://127.0.0.1:5173` 请求返回 `access-control-allow-origin: http://127.0.0.1:5173`、`access-control-allow-credentials: true`（`backend_cors_headers.txt`）。
- 复制 `.env.example` 为 `.env` 后再启动，配置正常加载：200，服务/版本/环境正确（`backend_startup_with_env.txt`、`backend_health_with_env.json`）；测试完成后已删除 `.env`。
- 停止进程后端口 8000 无监听。

### 6.2 前端启动与代理

实际启动命令（README 原命令）：

```bash
cd frontend
pnpm dev
```

验证结果：

- Vite v8.4.4 启动于 `http://127.0.0.1:5173/`。
- 首页 `GET /` → 200，`content-type: text/html`。
- Vite 代理 `GET /api/v1/system/health` → 200，返回与后端一致的 JSON。
- 端口 5173 在清理后无监听。

### 6.3 浏览器渲染验证

使用系统 Google Chrome headless（`--headless=new`）打开 `http://127.0.0.1:5173/`，`CHROME_EXIT=0`，DOM 中实际包含：

```text
服务正常
Personal Health Intelligence
0.1.0
development
个人健康智能分析系统
```

说明：`chrome_stderr_final.txt` 中有 macOS headless 环境的 `CVDisplayLinkCreateWithCGDisplay` 警告；这是 headless 显示能力提示，不是应用错误；DOM 渲染和接口结果正常。

### 6.4 证据文件

- [startup_verification.txt](startup_verification.txt)
- [backend_startup_final.txt](backend_startup_final.txt)
- [frontend_startup_final.txt](frontend_startup_final.txt)
- [backend_health_final.json](backend_health_final.json)
- [frontend_proxy_health_final.json](frontend_proxy_health_final.json)
- [frontend_startup_readme_command.txt](frontend_startup_readme_command.txt)
- [backend_startup_single.txt](backend_startup_single.txt)
- [backend_cors_headers.txt](backend_cors_headers.txt)
- [backend_startup_with_env.txt](backend_startup_with_env.txt)

---

## 7. 验收闸门逐项检查（G1）

- [x] **后端可启动，健康检查接口返回成功**：`uvicorn` 启动成功；`/api/v1/system/health` 200；见 `startup_verification.txt`、`backend_startup_final.txt`。
- [x] **前端可启动并访问后端健康检查**：`pnpm dev` 启动；首页 200；代理 `/api/v1/system/health` 200；Chrome 渲染出“服务正常”；见 `startup_verification.txt`。
- [x] **前后端测试可执行**：后端 8 passed；前端 5 passed；type-check/build 通过；见 `backend_pytest.txt`、`frontend_test.txt`、`frontend_typecheck.txt`、`frontend_build.txt`。
- [x] **`.env`、数据库、原始数据目录不会被误提交**：`git check-ignore` 对 `.env`、`backend/.venv/x`、`frontend/node_modules/x`、`frontend/dist/x`、`data/raw/导出.xml`、`data/phi.db` 均返回 IGNORED；仓库内无 XML/GPX/DB；见 [git_hygiene_check.txt](git_hygiene_check.txt) 与本报告第 8 节。
- [x] **没有在前端硬编码 API Key**：前端源码无 `ZHIPU`/API Key；`frontend/.env.example` 只有 `VITE_API_BASE_URL`；根 `.env.example` 中 `ZHIPU_API_KEY` 为空；见第 8 节。
- [x] **README 命令在当前环境实际验证通过**：`backend/.venv` 创建、依赖安装、`pytest`、`pnpm dev`（原命令）、`uvicorn`、`pnpm test`、`pnpm type-check`、`pnpm build`、`pnpm install --frozen-lockfile` 均已实际执行；`.env` 复制步骤也验证并清理。

**G1 结论：通过（等待用户/主控审核；不进入 Phase 2）。**

---

## 8. 已知警告与未解决问题

### 8.1 非阻塞警告

1. **后端测试弃用警告**：Starlette TestClient 提示“Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.” 测试仍全部通过。可在 Phase 2 或 Phase 8 前评估迁移到 `httpx2`；不影响 G1。
2. **前端构建 chunk 警告**：Vite 提示主 JS chunk 约 993 kB（gzip 319 kB）超过 500 kB。原因是当前全量引入 Element Plus；Phase 1 仅为骨架，Phase 7 做页面时再做按需引入/代码分割。
3. **Headless Chrome 显示警告**：`CVDisplayLinkCreateWithCGDisplay` 为 headless 环境警告，不是应用错误。
4. **TypeScript 版本**：最新为 7.0.2，但 vue-tsc/volar peer 要求 `<7`；当前固定 6.0.3。后续升级需等 vue-tsc 支持。

### 8.2 未完成事项（属于后续阶段）

- 数据库模型、迁移、SQLite 写入（Phase 2）。
- Apple Health 真实导入、CLI 目录导入、ZIP 上传、去重、导入批次（Phase 3）。
- 每日指标、个人基线、趋势与异常评估（Phase 4–5）。
- 智谱 GLM 接入与 AI 问答（Phase 6）；Key 暂未提供。
- 完整 Dashboard、五维页面、趋势页、AI 页（Phase 7）。
- 真实健康数据全链路验收、备份恢复、端到端测试（Phase 8）。
- 当前没有 `.env`；没有数据库；没有导入任何健康数据；没有 HealthKit/iOS 代码。

### 8.3 数据/隐私边界检查

- 仓库内无 `导出.xml`、`export_cda.xml`、GPX、ECG CSV、SQLite 数据库。
- `.env` 未保留；测试用 `.env` 已删除。
- `backend/.venv`、`frontend/node_modules`、`frontend/dist` 均被 `.gitignore` 排除。
- 前端没有 API Key；AI 默认关闭。
- 原始数据路径 `/Users/a1-6/Downloads/apple_health_export/` 未修改。

---

## 9. 方向一致性检查

- 是否符合 V2.0 产品定位：**是**。仍是单用户个人健康智能分析系统；没有多租户/SaaS/医疗器械化。
- 是否破坏未来 iOS 接入能力：**否**。使用 `/api/v1` JSON API；核心接口不依赖浏览器 Session；前端只通过 API 获取数据。
- 是否引入不必要的复杂度：**否**。Phase 1 只有健康检查、配置、日志、异常处理和基础前端；数据库/导入/AI 仍为空壳目录。
- 是否存在未经证实的健康结论：**否**。没有健康数据，没有健康结论，没有 0–100 分数，没有诊断表述。
- 是否保留数据来源/单位/时间/覆盖率设计：**是**。Phase 0 计划和数据模型草案已保留这些约束；Phase 1 尚未实现。
- 是否保护敏感数据：**是**。`.gitignore` 排除敏感路径；未导入数据；AI 未配置；前端无 Key。
- 是否存在没有真实实现却在 UI 展示的功能：**否**。UI 只展示真实调用的后端健康检查；其余为文字说明当前阶段。
- 是否有无法追溯到数据的健康结论：**否**。当前没有任何健康结论。
- 本阶段是否应该暂停等待人工审核：**是**。已停止在 Phase 1，不进入 Phase 2。

---

## 10. 下一阶段建议

- 是否建议进入下一阶段：**是，但需用户/主控审核通过后进入 Phase 2**。
- 前置条件：
  1. 审核 Phase 1 代码、测试与启动验证。
  2. 确认 Phase 2 数据模型采用 `health_samples` + `workouts` + `activity_summaries` + 任务书其余实体。
  3. 确认 Phase 2 是否引入 `httpx2` 或接受现有 TestClient 警告。
  4. 继续不提供 AI Key；Phase 6 前再配置。
- Phase 2 启动后第一步：SQLAlchemy/Alembic 模型与迁移 → Repository → 幂等/事务测试 → `reports/phase-02/self_review.md` → 等待审核。
