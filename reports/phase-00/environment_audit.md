# Phase 0 环境审计

- 审计时间：2026-12-16 23:10–23:20（Asia/Shanghai）
- 任务书：[V2.0《个人健康系统初步构建》](../../docs/V2.0《个人健康系统初步构建》.md)
- 审计范围：当前工作区、已有相关代码、开发机资源、Python/Node 依赖、数据库与网络、AI 配置
- 结论：**开发环境满足 Phase 1 启动条件**；需要重点处理的是：没有 Git 仓库、AI API Key 尚未配置、Python 依赖需在项目虚拟环境中补齐、原始数据是“解压目录”而非 ZIP。

---

## 1. 当前仓库与工作目录

| 项目 | 审计结果 |
|---|---|
| 当前工作目录 | `/Users/a1-6/Documents/deepseek-harness/default-workspace` |
| Git 状态 | **不是 Git 仓库**；`git rev-parse --show-toplevel` 返回 `fatal: not a git repository` |
| 根目录 README | 无 |
| 根目录工程配置 | 无 `pyproject.toml` / `requirements.txt` / `package.json` / `vite.config.*` / `docker-compose.yml` |
| 测试/规范配置 | 未发现 `pytest.ini`、`ruff.toml`、`.pre-commit-config.yaml`、lockfile |
| 现有 PHI 实现 | 未发现；只在 `apple-health-analysis/` 中存在前一轮探索性数据分析产物 |
| 新建项目根 | `/Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence` |

工作区中与健康项目相关的已有目录：

1. **`apple-health-analysis/`（当前工作区内）**
   - 前一轮对 Apple Health 数据包做的探索性盘点与原型分析。
   - 有 `parse_health.py`、`derive_metrics.py`、`daily_sums.py`、`extract_extra.py` 等流式/汇总脚本，以及 55 个文件的 SHA-256 清单、类型明细、每日指标 CSV 和 Excel。
   - 不是 Web 应用，没有 FastAPI、SQLite、Repository、测试、API 或前端。
   - 可复用的主要是：解析经验、字段语义、数据质量结论、对照校验基准；不能直接当生产后端使用。

2. **`/Users/a1-6/HermesEnabler/Research/HealthKitProbe`（项目外）**
   - 一个独立 watchOS 研究探针，基于公开的 HealthKit 读取权限和部分 private framework 探测。
   - 与 PHI 的产品定位不同，使用 watchOS/private API 研究，不是本项目的后端/前端实现。
   - 结论：**Phase 1–8 MVP 不依赖、不复用它**；未来 V2.5 原生 HealthKit 接入时可作为研究参考，但需重新审查权限、private API 风险和合规边界。

3. 其他目录（`death72-analysis`、`death72-experiment`、`fix-ppt` 等）与本项目无关，未修改。

本次只创建了新的项目根目录、`docs/` 与 `reports/phase-00/`，没有创建 FastAPI/Vue 代码，没有初始化 Git，没有安装依赖。任务书已复制到 `docs/` 作为项目内留档；原始 `Downloads` 中的任务书未改动。

---

## 2. 硬件与操作系统

| 项目 | 结果 |
|---|---|
| 系统 | macOS 27.2.1（Build 26B131） |
| 架构 | arm64 |
| 逻辑 CPU | 10 |
| 内存 | 16 GiB（17,179,869,184 bytes） |
| 可用磁盘 | 约 249 GiB（`/System/Volumes/Data`） |
| 系统时区 | Asia/Shanghai（CST） |
| 当前时间 | 2026-12-16 23:12 CST |

判断：内存、CPU、磁盘均足够；主要压力来自 879 MB XML 与 1.95M 条记录，而不是机器资源本身。

---

## 3. 运行时与工具

| 工具 | 版本/路径 | 用途判断 |
|---|---|---|
| Python（系统，Anaconda） | 3.12.7，`/Users/a1-6/anaconda3/bin/python3` | 建议作为 Phase 1 项目 `.venv` 的基础解释器 |
| Python（DSH runtime） | 3.12.14 | 只含 pandas/numpy/lxml/openpyxl 等数据依赖，缺少后端栈；不用于本项目 |
| pip | 24.2 | 可用 |
| `venv` | 可用 | Phase 1 应创建项目虚拟环境 |
| Node | 24.15.0 | 足够运行 Vue 3/Vite |
| npm | 11.12.1 | 可用 |
| pnpm | 12.11.2，`/Users/a1-6/.npm-global/bin/pnpm` | 建议作为前端包管理器 |
| SQLite | 3.45.3 | 满足 MVP |
| Git | 2.54.0 | 可用；当前工作区尚未初始化仓库 |
| Docker | 29.3.1 | 可用，但本地 MVP 不要求 |
| 浏览器 | Google Chrome、Microsoft Edge、Safari | 可供前端手工验收；自动化浏览器工具尚未配置 |

---

## 4. Python 依赖现状

系统 Python 3.12.7 中已存在（可直接复用，但建议仍在项目 `.venv` 中固定版本）：

| 包 | 版本 |
|---|---|
| SQLAlchemy | 2.0.34 |
| Alembic | 1.20.0 |
| Pydantic | 2.14.1 |
| pydantic-settings | 2.14.2 |
| pandas | 2.2.2 |
| NumPy | 1.26.4 |
| SciPy | 1.13.1 |
| scikit-learn | 1.5.1 |
| pytest | 7.4.4 |
| httpx | 0.27.0 |
| lxml | 5.2.1 |
| PyArrow | 19.0.0 |
| openpyxl | 3.1.5 |
| requests | 2.34.2 |
| anyio | 已安装 |
| greenlet | 3.0.1 |
| itsdangerous | 2.2.0 |

**缺少（Phase 1/6 需要安装到 `.venv`）**：

- `fastapi`
- `uvicorn`
- `starlette`（FastAPI 依赖，会随之安装）
- `python-multipart`（文件上传需要）
- `zhipuai`（或改用 `httpx` 直接调用智谱 HTTP API）
- `pytest-asyncio`（如果采用 async 测试；MVP 可先用同步 SQLAlchemy，减少依赖）

补充：

- DSH runtime 的 Python 只有 pandas/numpy/lxml/openpyxl 等，缺少 SQLAlchemy、FastAPI、Alembic 等；**不应用它运行项目**。
- 建议 Phase 1 创建 `backend/.venv`（或项目根 `.venv`），使用系统 Python 3.12.7，并生成锁定的 `requirements.txt`/`requirements.lock`；不要直接安装进 Anaconda base。
- 依赖安装完成后必须实际运行 `uvicorn`、`pytest`、`curl /api/v1/system/health` 验证，而不是只看 `pip list`。

---

## 5. 前端工具链

- Node 24.15.0、npm 11.12.1、pnpm 12.11.2 已安装。
- 全局 npm 包目前只有 `@deepseek-ai/dsh` 与 `pnpm`，**Vue/Vite/Element Plus/ECharts/Vitest 尚未安装**。
- pnpm registry 配置为 `https://registry.npmjs.org/`。
- Chrome、Edge、Safari 可用于手工页面检查；当前未安装 Playwright。
- 计划：Phase 1 使用 pnpm 安装并锁定 Vue 3 + TypeScript + Vite + Element Plus + ECharts；Phase 7/8 增加 Vitest 前端测试，并视需要配置 Playwright 做端到端浏览器测试。

---

## 6. 数据库、网络与端口

| 项目 | 结果 |
|---|---|
| SQLite CLI | 3.45.3 |
| 8000 / 5173 端口 | 当前无监听进程 |
| PyPI | 可达（HTTP 200） |
| npm registry | 初测 5 秒超时；随后复测 HTTP 200、约 1.0 秒 |
| 智谱 API 域名 `open.bigmodel.cn` | 可达（HTTP 200，约 0.15 秒） |
| 说明 | 网络总体可用，但 npm 曾出现一次超时；Phase 1 安装依赖需准备重试/镜像方案 |

---

## 7. AI 配置现状

- 环境变量中未发现 `ZHIPU_API_KEY`、`ZHIPU_BASE_URL`、`ZHIPU_MODEL`、`AI_ENABLED`、`GLM_*` 等配置。
- 项目内未发现相关 `.env` 文件；`zhipuai` Python 包未安装。
- `https://open.bigmodel.cn/` 可达，但尚无可用 API Key。
- 影响：
  - **不阻塞 Phase 1–5**（前端、数据库、导入、分析、评估可以先做）。
  - **阻塞 Phase 6 的真实 LLM 联调与 Phase 8 的 AI 验收**。Phase 6 可以先使用 mock/禁用状态开发，但在正式验收前需要用户提供可用的 `ZHIPU_API_KEY` 并确认模型 ID。
- 计划配置：`ZHIPU_API_KEY`、`ZHIPU_BASE_URL`、`ZHIPU_MODEL`、`AI_ENABLED`、`AI_REQUEST_TIMEOUT` 全部放后端环境变量；默认 `AI_ENABLED=false`，前端不接触 Key。

---

## 8. 现有项目约定与可复用内容

- **无**根目录级项目规范（无 `AGENTS.md`、无共同 README、无 lockfile、无 linter/formatter 配置）。
- `apple-health-analysis` 已有可复用的工程经验：
  - Apple Health XML 的流式解析方式（`lxml.etree.iterparse`）。
  - `Record` 嵌套在 `Workout` 时的重复计数问题。
  - HRV 逐跳数据、睡眠分期重叠、步数跨设备重叠、血氧 0–1 刻度等字段语义。
  - 以 1,950,277 条顶层记录、42 类指标、65 次运动、857 条活动汇总作为后续导入核对基准。
- 但这些脚本是探索性代码，缺少：
  - SQLite 持久化、事务、批次、幂等/去重。
  - Repository 层、API、配置/日志/错误处理。
  - 测试、类型检查、前端。
  - 生产级 ZIP 安全校验与上传流程。
- 结论：**复用其知识和校验规则，不复用其脚本作为生产实现**。

---

## 9. 环境风险与处理建议

| 风险 | 等级 | 影响 | 处理建议 |
|---|---|---|---|
| 当前工作区不是 Git 仓库 | 中 | 无法追踪 Phase 变更、回滚和自审核 | Phase 1 在项目根初始化 Git，建立 `.gitignore`，提交 Phase 0 报告基线 |
| 后端依赖缺失（FastAPI/uvicorn 等） | 低 | Phase 1 无法直接启动 | 创建项目 `.venv`，安装并锁定依赖，实际启动验证 |
| AI Key 未配置 | **阻塞 Phase 6 验收** | AI 无法真实联调 | 用户提供 Key/模型 ID；Phase 6 先用 mock/`AI_ENABLED=false` 开发，验收前补真实配置 |
| npm 曾超时一次 | 中 | 前端依赖安装失败 | 使用 pnpm、重试、必要时切换镜像；安装后检查 lockfile 与构建 |
| 系统 Python 与 DSH runtime 版本不同 | 低 | 环境混淆、依赖污染 | 固定使用项目 `.venv` + 系统 Python 3.12.7；文档注明解释器路径 |
| 1.28 GB 原始数据 + 1.95M 行记录 | 中 | 导入/上传耗时长，SQLite 写入压力 | 流式解析、分批事务、进度轮询、SQLite WAL；实际跑一次性能基准 |
| 现有 `HealthKitProbe` 使用 private API | 中 | 误用会导致合规/审核风险 | 不纳入 MVP；未来单独审查，不把 private framework 结果写进产品 |
| 无项目级规范 | 低 | 代码风格/测试不统一 | Phase 1 定义 README、目录、配置、日志、异常与测试规范 |

---

## 10. G0 环境相关结论

- [x] 明确当前工作目录：`/Users/a1-6/Documents/deepseek-harness/default-workspace`
- [x] 明确项目根：`.../personal-health-intelligence`（新建，目前只有 `docs/` 与 `reports/phase-00/`）
- [x] 已检查 Git 状态：不是 Git 仓库
- [x] 已检查已有实现：`apple-health-analysis` 是探索性分析；`HealthKitProbe` 是项目外 research probe，不用于 MVP
- [x] 已检查运行时：Python/Node/SQLite/Git/Docker/浏览器/网络
- [x] 没有安装依赖、没有改原始数据、没有开始 Phase 1
