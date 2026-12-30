# Personal Health Intelligence (PHI)

个人健康智能分析系统。当前版本 **V4.0（前端交互整改：四页统一设计令牌、四扇区圆环、按数据性质选图、结论优先的 AI 页、每条信息只出现一次的档案页）**；V3.0/V3.2 与 V2.0 Phase 0–8 已完成并归档。

- 项目根：`personal-health-intelligence/`
- 当前阶段：V4.0 前端整改 Phase 0–8 完成；V3.0 迭代与 V2.0 MVP 已完成
- 首期数据源：Apple Health 导出包；原始数据**不复制进仓库**
- AI：默认关闭；本地 `.env` 已配置后端 Key 与 `glm-4.7-flash`；真实 `metric_trend`、`weekly_summary`、`health_qa` 均有成功审计；Key 不入库、不写前端/日志

## 给用户 / 同伴：两个平台的分发包

仓库按平台分了两个可以直接下载使用的版本，**不需要安装 Node，也不需要克隆整个仓库**：

| 平台 | 分支 | 下载后如何使用 |
|---|---|---|
| **Windows 10/11（64 位）** | [`windows-release`](https://github.com/2030573715-alt/personal-health-intelligence/tree/windows-release) | 下载该分支（或 Release 里的 zip 包），解压后**双击 `PHI.exe`**；浏览器会自动打开 `http://127.0.0.1:8000/` |
| **macOS** | [`macos-release`](https://github.com/2030573715-alt/personal-health-intelligence/tree/macos-release) | 下载该分支，解压后**双击 `PHI-macOS-启动.command`**；首次运行会自动准备 Python 环境（约 1 分钟，需要联网），之后直接启动 |

- 两个分支都自带已构建的前端；**都不包含**真实健康数据、数据库、`.env` 或 API Key。
  首次打开是空状态，在 Profile 页导入自己的 Apple Health 导出即可；导入成功后会自动重建指标与评分。
- 想直接看到 `data/phi.db` 里的数据：把这个文件放进 `data/` 目录再启动。
- 详细说明见 [desktop/README.md](desktop/README.md) 与各分支根目录的 `安装使用说明.md`。
- `main` 分支是开发分支，保留完整源码与测试；日常启动也可用 `./scripts/run_phi.sh`（macOS）或
  `backend/.venv/bin/python desktop/phi_desktop.py`。

## V3.0 主要变化（当前）

- **四维评分**：基础生命体征与恢复 40% / 运动与体能 30% / 日常行为与生活环境 20% / 心理与压力状态 10%；因子 0–10、维度 0–100、总分 0–100 与五档评级，全部由后端确定性规则计算；`algorithm_version=3.0.0`，`rule_version=factor-rules-3.0.0`。配置 `backend/app/analytics/scoring/rules_v3_0.json`。
- **真实数据回放**：当前 DB 最新 2026-12-16；总分 **68.99（一般）**，恢复 65.42 / 运动 81.26 / 行为 62.53 / 压力 59.39；16 个有效因子；详情见 [Phase 2 回放报告](reports/v3/phase-02/scoring_replay_report.md)。
- **信息架构（V4.0）**：侧栏四个入口——Now `#/dashboard`、Trends `#/longevity?window=90`、AI `#/ai`、Profile `#/profile`。维度不再是独立页面，而是 Now 页圆环上的一个状态（`#/dashboard?dimension=recovery`）；旧链接 `#/assessment/{dimension}` 会改写到该地址。二级页面：`#/metric/{metric}?window=90`、`#/factor/{dimension}/{factor}`。
- **Now 页（V4.0）**：三层结构——结论句、四扇区圆环、2–3 条变化。扇区角度 = 维度权重 40/30/20/10（分数不改变角度），颜色 = 维度领域色，环心为总分。点击扇区：圆环左移、被选扇区转到三点钟、连接线连到详情面板、环心换成维度分、能量条按分数充能、环下换成该维度的因子卡；再点一次或点空白复位。评分规则、权重与后端数据未变，见 [V4.0 实施报告](docs/V4.0/implementation_report.md)。
- **V3 API**（additive，旧 V2 API 留 legacy）：`/api/v1/v3/dashboard/current-status`、`/api/v1/v3/assessments/overview|{dimension}|{dimension}/factors/{factor}`、`/api/v1/v3/longevity/cards`、`/api/v1/v3/insights/highlights`、`/api/v1/v3/health-record/coverage|devices`。
- **数据质量**：步数分钟来源优先级去重经全量审计（raw 13,873,713 → 8,205,600.72，-40.86%；逐日 0 mismatch）；年度复算（workout_count 50→11→4 等）与不完整年度标注；55,217 个同组多记录分钟作为待判定标记，未删除。见 [STEP_DEDUP_RULES.md](docs/v3/STEP_DEDUP_RULES.md)、[annual trends](reports/v3/phase-03/annual_trends_validation.md)。
- **V3.0 AI**：只读 `get_v3_scoring` 工具 + prompt v2；weekly evidence E1=V3 四维评分、E2=旧趋势。**V3 weekly live 尝试返回 502 `ai_invalid_output`（audit 12，未采用）**，V3 live 成功尚未验证；详见 [AI 隐私验证](reports/v3/phase-07/ai_privacy_validation.md) 与 [known issues](docs/known-issues.md)。
- **测试**：backend **144 passed**，frontend **205 passed**（19 个文件），`pnpm type-check` / `pnpm build` 通过；headless Chrome smoke **90 PASS**（1440/390，无 console error/exception）；独立评分复核 `ok: true`、0 处不符。
- **文档**：[V4.0 实施报告](docs/V4.0/implementation_report.md)、[视觉回归](docs/V4.0/visual_regression.md)、[性能报告](docs/V4.0/performance_report.md)、[评分回归](docs/V4.0/score_regression_report.md)、[V3 Phase 0–8 进度](reports/v3/PROGRESS.md)、[V3 评分规范](docs/v3/SCORING_SPEC_V3.md)、[因子数据字典](docs/v3/FACTOR_DATA_DICTIONARY.md)、[已知问题](docs/known-issues.md)。已有 V3.0 启动步骤和旧 V2 Phase 8 历史说明保留在下方。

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
- Phase 4 每日指标：24 个指标、**14,896** 条 `daily_metrics` 行；个人基线 **96** 条快照（30/90/365/all × 24），80 sufficient / 16 insufficient
- Phase 4 查询：`GET /api/v1/metrics`、`/api/v1/metrics/{metric}/series?window=7|30|90|365|all`、`/api/v1/metrics/{metric}/baselines`
- Phase 4 时后端测试 64 条（新增 15 条；含 Phase 1/2/3 回归）
- Phase 5 趋势：`trend-v1` 规则、7/30/90/365 当前/参考/基线比较、稳健偏离、方向规则、六种标签、五个维度、`overall` 综合摘要
- Phase 5 结果：**120 条 `health_assessments`**（96 metric + 20 dimension + 4 overall）；四窗口整体状态均为 attention；Phase 5 完成时 `health_insights` 仍为 0
- Phase 5 API：`/api/v1/metrics/{metric}/trend`、`/api/v1/assessments/overview`、`/api/v1/assessments/{dimension}`
- Phase 5 测试：后端共 **79 条**（新增 15 条；含 Phase 1–4 回归）
- Phase 6 AI：智谱 OpenAI 兼容 Chat Completions 接入、超时/重试/限流/额度降级、六个只读健康工具、周报/趋势解释/问答、结构化 JSON 校验、数值 grounding、数据不足强制说明、医疗/因果禁词、PII scrub、request/usage/tool 审计
- Phase 6 当前：本地 `.env` 已启用 AI（后端 `glm-4.7-flash`）；真实 `metric_trend` 请求 201 成功（`health_insights` id 5/6）；Phase 8 临时库真实 `health_qa` 成功（id 1）；正式库已有 weekly_summary 成功 id 11。正式库 `health_insights` 当前 11 行（3 success + 8 failed 审计）
- Phase 6 测试：后端共 **131 条**（新增 52 条：Phase 6 原 49 + live 修复 3；含 Phase 1–5 回归）；mock transport/fake provider 覆盖全部流程；真实智谱 metric_trend live smoke 通过
- Phase 7 Web：hash 路由 + 响应式侧栏；Dashboard、五个专项评估、长期趋势（ECharts）、AI 洞察与对话、健康档案与 Apple Health 导入（真实 API / FormData）；data/window switches、404、loading/empty/error/no-permission
- Phase 7 真实验收：headless Chrome 在 1440px/390px 跑通所有主要路由（无横向溢出、无 console error/exception）；真实 window/metric 切换、数据不足隐藏趋势图、AI 失败审计详情和状态 smoke 均验证
- Phase 7 测试：前端 **29 条通过**（新增 24 条）；`pnpm type-check` + `pnpm build` 通过；后端 131 条回归通过；真实调用页面加载不触发模型
- Phase 8 全链路：全新临时库从原始导出 ZIP 完整导入（1,950,277 样本、42 类、9 来源、65 运动、857 ActivitySummary、55 资产）、独立 XML 抽样重算 7 日期 × 当日全部指标（125 行）+ 96 基线 + 120 评估全部一致（2,926 检查、0 mismatch）、重复导入幂等、坏/空文件与 AI 降级、备份恢复、重启完整性、1440/390 浏览器 smoke、敏感数据扫描均通过
- 待解决问题：`docs/known-issues.md`（P6-KI-01 已关闭、P6-KI-04 计数核对；P6-KI-02/03/05 与 P8-KI-01..06 保留，不阻塞 G8；详见文档）
- 当前本地 `data/phi.db` 约 1.2 GB（含真实导入数据；Git 忽略，仅本地）

> Phase 8 已完成全链路测试与交付，G8 自审核通过，等待用户审核；V2.0 MVP 全部交付项已实现，未生成 0–100 健康分、未做医学诊断。

## 目录

```text
backend/
  app/
    api/v1/          # /api/v1 路由
    core/            # 配置、日志、异常
    db/              # Base、Session、Alembic 迁移、备份
    ai/              # Phase 6 Provider、只读工具、prompt、校验、审计
    importers/       # Apple Health 解析、导入、CLI
    models/          # SQLAlchemy 模型
    repositories/    # Repository/DAO
    schemas/         # Pydantic schema
  tests/             # Phase 1–6 后端回归测试（Phase 7 只改前端；Phase 8 另见 reports/phase-08/scripts）
frontend/
  src/
    api/             # typed API client 与真实接口
    components/      # Phase 7 状态标签、图表、洞察详情、健康状态
    views/           # Dashboard / 五维 / 长期趋势 / AI / 档案导入
    router.ts        # hash 路由与 query
data/
  raw/               # 原始健康数据：不提交（仅 .gitkeep）
  processed/         # 处理结果：不提交（仅 .gitkeep）
  backups/           # SQLite 备份：不提交（Git 忽略）
docs/                # 架构、决策、数据模型、任务书
reports/phase-00/    # Phase 0 审计
reports/phase-01/    # Phase 1 自审核与证据
reports/phase-02/    # Phase 2 自审核与证据
reports/phase-03/    # Phase 3 自审核、导入报告与证据
reports/phase-04/    # Phase 4 自审核、质量报告与证据
reports/phase-05/    # Phase 5 自审核、质量报告与证据
reports/phase-06/    # Phase 6 自审核、AI 验证与降级证据
reports/phase-07/    # Phase 7 自审核、浏览器 smoke、截图
reports/phase-08/    # V2 Phase 8 全链路、独立验证、边界、备份恢复、截图与脚本
reports/v3/          # V3.0 Phase 0–8 报告、证据、截图
backend/app/analytics/scoring/  # V3 规则 JSON、评分引擎、V3 service
```

## 环境要求

- macOS / arm64（当前开发机）
- Python 3.12.7（系统 Anaconda；项目使用 `backend/.venv`）
- Node 24 + pnpm 12（当前开发机）
- SQLite 3.45（已使用）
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
- 网页上传 `POST /api/v1/imports/apple-health` 成功后，同一请求会自动重建 daily_metrics / baselines / assessments / V3 score（真实数据约 7 秒），所以上传成功即可看到完整分析；`POST /api/v1/analytics/rebuild` 与健康档案页的“重新整理分析”按钮可单独触发重算。CLI `import` 仍只负责导入，之后需再执行 `analytics rebuild`。
- 实际第一次导入：**1,950,277** 条 `health_samples`（42 类）、**65** 条 `workouts`、**857** 条 `activity_summaries`、**55** 条 `source_assets`；`records_skipped_nested=3`、`records_failed=0`。
- 同一包重复导入：`records_inserted=0`、`records_skipped_duplicate=1,950,277`；Workout/ActivitySummary/source_assets 也均为 0 新插入。
- source_assets：主 XML 1、CDA 1、ECG CSV 11、GPX 42；55 个 sha256 与 Phase 0 manifest 一致。
- HRV 逐跳不落库（4,256 条 HRV 记录 / 234,051 beats 只做 summary 计数）；CDA 不解析；ECG/GPX 不解析为样本。
- 详见 [导入说明](docs/import/apple-health.md) 与 [实际导入数据质量报告](reports/phase-03/import_report.md)。

## 每日指标与个人基线（Phase 4）

```bash
cd backend
.venv/bin/python -m app.analytics.cli rebuild
```

- Phase 4 重建在单事务内替换 `daily_metrics` 与 `health_baselines`；实际 24 个指标、14,896 个日指标、96 个基线快照。`rebuild` 现在也会重建 Phase 5 assessments（也可用 `assess` 只重建评估）。
- 缺失日期不补 0；点采样指标按来源组每日取一个（Watch S5/S11 合并，Watch 优先）；步数按“区间摊分 + 每分钟来源优先级”合并。
- 基线：每日值中位数 + P25/P75；窗口 30/90/365/all，最低有效天 30d=15、90d=45、365d=180、all=30；VO₂Max、血氧等稀疏指标额外最低 20 天；不足时中心值为 null、`sufficient=false`。
- 查询：`GET /api/v1/metrics`、`GET /api/v1/metrics/heart_rate/series?window=30`、`GET /api/v1/metrics/heart_rate/baselines`；覆盖率和缺失日期在 series coverage 中解释。
- 文档：[每日指标口径](docs/algorithm/daily-metrics.md)、[个人基线口径](docs/algorithm/baselines.md)、[Phase 4 质量报告](reports/phase-04/quality_report.md)。
- 趋势评估、标签与五维综合状态见下一节（Phase 5）。

## 趋势评估与综合状态（Phase 5）

```bash
cd backend
.venv/bin/python -m app.analytics.cli assess    # 只重建 health_assessments
.venv/bin/python -m app.analytics.cli rebuild   # daily + baselines + assessments
```

- 规则版本 `trend-v1`；7/30/90/365 窗口：当前周期 vs 前一等长周期；个人基线为当前周期之前的全部个人历史（不把当前周期收入基线）。
- 24 个指标均有方向规则和 min scale；12 个核心指标全部有显式方向。HRV 的高值只在个人基线内解释，显著高于基线先标 `out_of_baseline`，不直接称为改善。
- 标签：`improving / stable / declining / fluctuating / out_of_baseline / insufficient_data`；公平地保留 `valid_days`、coverage、sample_count、阈值和完整 evidence。
- 五维：heart、sleep、fitness、activity、vitality；聚合取 worst-important，**不掩盖单项异常或数据不足**；不做 0–100 健康分。
- 实际 120 行：96 metric + 20 dimension + 4 overall；当前四个窗口 overall 状态均为 attention（7d declining、30d fluctuating、90d declining、365d fluctuating）。实际指标标签合计：improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient_data 29。
- API：`GET /api/v1/metrics/heart_rate/trend?window=30`、`GET /api/v1/assessments/overview?window=30`、`GET /api/v1/assessments/heart?window=30`；dimension 也支持 `overall`。
- 文档：[趋势评估口径](docs/algorithm/trend-assessment.md)、[Phase 5 质量报告](reports/phase-05/quality_report.md)、[规则决策](docs/decisions/0005-phase-5-trend-rules.md)。
- AI 服务、工具边界与降级见下一节（Phase 6）。

## AI 服务与只读工具边界（Phase 6）

```bash
cd backend
.venv/bin/python -m app.analytics.cli rebuild   # Phase 4/5 的非 AI 分析仍可独立运行
```

- `POST /api/v1/ai/insights/generate`：`weekly_summary` 或 `metric_trend`（metric + window）。
- `POST /api/v1/ai/chat`：自然语言问题；模型只能通过 allow-list 只读工具取得数据。
- `GET /api/v1/ai/status`：显示 enabled/configured/model/prompt versions；**不含 API Key**。
- `GET /api/v1/insights`、`GET /api/v1/insights/{id}`：成功/失败审计。
- 只读工具（六个）：`list_metrics`、`get_metric_summary`、`compare_periods`、`get_health_assessment`、`get_data_coverage`、`get_recent_insights`。没有 SQL/file/网络写工具。
- Provider：后端 `httpx` 调用 `ZHIPU_BASE_URL/chat/completions`；`ZHIPU_API_KEY`（SecretStr，仅后端）、`ZHIPU_MODEL`（环境配置，无硬编码默认值）、超时、重试退避、本地限流、429/额度/认证错误分类。
- 输出：严格 JSON，数值必须由 evidence ids grounding；数据不足时 `data_gaps` 非空；拒绝诊断/医疗/因果断言；不向模型发送原始 XML、GPS、ECG、设备唯一标识。
- 审计复用 `health_insights`（no schema change）：模型/提示词版本/请求状态/工具轨迹/evidence/usage/validation/失败错误码；QA 不保存原文问题，仅 redacted/hash。
- 当前本地已配置后端 Key/模型：真实 metric_trend live smoke 成功；weekly/health_qa 的 live 在测试时段被智谱 1305 阻塞（mock 已覆盖）。未配置时 AI 接口返回 503 降级，评估/趋势/序列等非 AI 接口仍正常。
- 文档：[AI 服务与工具边界](docs/ai/architecture.md)、[Phase 6 质量报告](reports/phase-06/quality_report.md)、[真实 live 验证 addendum](reports/phase-06/live_validation_addendum.md)、[AI 边界决策](docs/decisions/0006-ai-boundaries.md)。
- 前端 AI 页面、五维评估、长期趋势、健康档案/导入见下一节（Phase 7）；只有用户主动点击才会调用外部模型。

## Web 前端（V2.0 Phase 7，历史记录）

> 下面是 V2.0 当时的路由与实现。**当前路由见上文「信息架构（V4.0）」**：
> 五维评估页与 `#/trends` 已不存在，侧栏改为四个入口，抽屉导航改为底部固定栏。

```text
#/dashboard                          Dashboard（整体状态/数据质量/重点变化/五维入口）
#/assessment/heart|sleep|fitness|activity|vitality   五个专项评估
#/trends?metric=heart_rate&window=30              长期趋势
#/ai                                AI 洞察与对话
#/profile                           健康档案与数据导入
```

- 桌面固定侧栏；<=900px 顶部菜单 + 抽屉导航 + 遮罩；<=640px 单列卡片/可横向滚动表格。
- Dashboard、专项、趋势页显示数据期间、覆盖率、数据充分性和 caveats；7/30/90/365 与指标选择写入 URL 并重新请求真实 API。
- 趋势图只由 `/metrics/{metric}/series` 的真实 points 生成；数据不足（如 vo2max 30 天）隐藏图表/周期比较，显示有效天、最低要求和原因；不补零、不生成假图。
- 五个专项页共享 `DimensionView`；选择成员查看该指标系列/趋势；维度 partial/insufficient 有明确警示。
- AI 页面加载只读、不自动调模型；仅用户点击生成/发送后 POST；失败显示 code/message/fallback/audit id；成功显示模型/prompt/usage/validation/tool_calls/evidence/citations/data_gaps。历史包含 failed 审计，可选择查看错误。
- 档案/导入页读取真实 metrics/imports；上传 Apple Health ZIP/XML 用 FormData 到 `/api/v1/imports/apple-health`，成功后刷新档案。大文件建议 CLI。
- 真实数据：runtime source 无静态健康数值/假接口；测试 fixture 只在 `.test.ts`。无权限（401/403）、loading、empty、error 均有 UI 状态。
- 浏览器 smoke：`pnpm dev` + headless Chrome（1440/390，所有主要路由，真实 window/metric 切换，移动抽屉，AI 失败详情）；脚本 `reports/phase-07/ui_smoke_cdp.mjs`、`ui_state_smoke_cdp.mjs`，输出 `ui_smoke.txt`、`ui_state_smoke.txt`，截图在 `reports/phase-07/screenshots/`。
- 文档：[Phase 7 Web 架构](docs/architecture/phase-7-web.md)、[Phase 7 前端决策](docs/decisions/0007-phase-7-ui.md)、[Phase 7 质量报告](reports/phase-07/quality_report.md)、[Phase 7 自审核](reports/phase-07/self_review.md)。
- 读取前端页面：`http://127.0.0.1:5173/`（开发态 `pnpm dev`；Vite 将 `/api` 代理到 `127.0.0.1:8000`）。生产构建在 `frontend/dist/`，由 `pnpm build` 生成。

## 全链路测试与交付（Phase 8）

- 原始包完整导入：只读原始 `~/Downloads/apple_health_export` 打成的 38 MB ZIP（`导出.xml` 879,201,496 bytes、CDA/ECG/GPX 共 55 文件）在全新迁移的临时库完整导入，**1,950,277** 条 `health_samples`、42 类、9 个来源、65 workouts、857 activity_summaries、55 source_assets；`records_seen=1,950,277, records_inserted=1,950,277, records_failed=0`；导入 460.03s；随后 rebuild 7.15s → 14,896 daily / 96 baseline / 120 assessment（与正式库业务 digest 完全一致）。
- 独立验证：[scripts/independent_verification.py](reports/phase-08/scripts/independent_verification.py) **不 import 应用分析代码**，流式读取原始 `导出.xml`，独立重算 7 个日期（2024-10-20、2025-11-15、2026-03-15、2026-04-12、2026-04-15、2026-12-10、2026-12-16）× 当日全部指标共 125 行（覆盖 heart/sleep/fitness/activity/vitality 五维），并独立重算 96 基线、96 metric 评估、20 维度 + 4 overall；**2,926 项检查、0 mismatch**。
- 重复导入同一 ZIP：`records_inserted=0`、`records_skipped_duplicate=1,950,277`、workouts/summaries/assets 0 新增；仅新增第二条 completed 导入批次审计；业务行数、daily/baseline/assessment digest 与标签分布不变（随后 rebuild 仍一致）；耗时 351.5s。
- 错误/空数据/降级：空文件、伪装 ZIP、路径穿越 ZIP、无 HealthData ZIP、损坏 XML、空 HealthData 均有结构化错误或诚实 0 条完成；失败批次清理无残留；AI 关闭返回 503 `ai_disabled` + fallback；API 404/400/422 错误格式、网页小包上传与重复上传均验证（33 项边界检查通过）。
- AI：临时库真实 `health_qa` HTTP 200 成功（审计 id 1、validation 三项通过、6 个工具调用 E1–E6）；紧随其后的 weekly_summary/metric_trend 各 1 次返回 503 `ai_model_busy`（审计 id 2/3，无伪造答案）；正式库已有真实 weekly_summary id 11 与 metric_trend id 5/6 成功。证据链脚本核对成功洞察的 evidence id、validation、usage、data_gaps 与原始 XML 最小化；正式库 11 条 = 3 success + 8 failed，临时库 3 条 = 1 success + 2 failed。
- 备份恢复：clean 库在线 backup（11.1s）→ 人为删除 297 daily / 4 baseline / 3 insights → restore（25.8s）→ 计数与 digest 全恢复、`integrity_check=ok`、外键 0 违例；重启后端后 API 数据正常。正式库在线备份到（Git 忽略）`data/backups/phi-phase8-pre-restore-20261219-191827.db` 后实际 restore（23.8s），前后 counts/digests 完全一致。
- 浏览器（1440 + 390）：31 项检查通过——Dashboard 数字等于 API、window/metric 切换、五维页面、数据不足隐藏图、AI 成功/失败证据详情、24 指标档案 + 2 导入批次、移动抽屉；无 console error / exception / 横向溢出。生产构建 `pnpm build` + `pnpm preview` 的 Dashboard 也加载真实 API 数据（VITE_API_BASE_URL）。
- 敏感数据扫描：真实 API Key 未出现在 452 个 tracked 文件、361 个 docs/reports/dist 文件、88 个 Phase 8 日志、git history、DB 文本字段或 API 响应；`.env` 已忽略且未跟踪；无 DB/原始数据/备份/构建产物被跟踪。
- 文档：[部署指南](docs/deployment.md)、[用户操作指南](docs/user-guide.md)、[V2.1/V2.5 路线](docs/roadmap.md)、[Phase 8 质量报告](reports/phase-08/quality_report.md)、[Phase 8 自审核](reports/phase-08/self_review.md)、[独立验证报告](reports/phase-08/independent_verification.md)、[备份恢复报告](reports/phase-08/backup_restore_report.md)。

## 前端启动

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://127.0.0.1:5173>。开发模式下 Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。若后端部署在别处，可在 `frontend/.env` 设置 `VITE_API_BASE_URL`（参考 `frontend/.env.example`）。

## 测试与构建

```bash
# 后端（Phase 1–8；Phase 8 未改后端业务代码）
cd backend
.venv/bin/pytest

# 前端（Phase 7 实现；Phase 8 回归）
cd frontend
pnpm test
pnpm type-check
pnpm build
```

说明：`backend/requirements.txt` 为运行时依赖，`requirements-dev.txt` 额外包含测试依赖，`requirements.lock.txt` 为当前环境的完整 `pip freeze`。Phase 3 新增 `lxml==6.2.1`（流式 XML 解析），其余依赖未变；Phase 4 和 Phase 5 没有新增依赖；Phase 6 将 `httpx==0.29.0` 从测试依赖提升为运行时依赖（已安装，lock 已有），并新增 AI 配置项（不包含 Key）。Phase 7 无新增依赖：复用已有 Vue/TypeScript/Vite/ECharts/Element Plus；视图懒加载；移除了不必要的 Element Plus 全局插件注册，保留 HealthStatus 的按需导入。Phase 8 无运行时代码改动、无新增依赖、无 schema 迁移；新增 `reports/phase-08/scripts/` 验证脚本与交付文档。

## 项目约束

- 不把 `导出.xml`、`export_cda.xml`、GPX、ECG、数据库、`.env`、密钥、虚拟环境或 `node_modules` 提交到 Git。
- 不使用虚构数据作为正式验收依据；Phase 0–2 不使用健康数据作为功能数据；Phase 3 正式验收使用真实数据包。
- 健康指标由后端确定性计算；AI 不计算指标，也不作诊断。
- 默认只监听 `127.0.0.1`；在鉴权设计完成前不暴露公网。
- Apple Watch Series 5 / Series 11 统一分析、保留 source/device 追溯；导入已完成，合并/汇总规则在 Phase 4 实现，趋势规则在 Phase 5 实现。
- 当前阶段不实现 HealthKit/iOS App；V2.0 前端不做用户登录/权限系统（仅本机 loopback），但已处理 API 401/403 的 UI 状态。

## 相关文档

- [Phase 0 环境审计](reports/phase-00/environment_audit.md)
- [Phase 0 数据包审计](reports/phase-00/data_package_audit.md)
- [Phase 1–8 实施计划](reports/phase-00/implementation_plan.md)
- [Phase 1 自审核](reports/phase-01/self_review.md)
- [Phase 2 自审核](reports/phase-02/self_review.md)
- [Phase 3 自审核](reports/phase-03/self_review.md)
- [Phase 4 自审核](reports/phase-04/self_review.md)
- [Phase 5 自审核](reports/phase-05/self_review.md)
- [Phase 6 自审核](reports/phase-06/self_review.md)
- [Phase 6 真实 live 验证 addendum](reports/phase-06/live_validation_addendum.md)
- [Phase 7 自审核](reports/phase-07/self_review.md)
- [Phase 8 自审核](reports/phase-08/self_review.md)
- [V3 进度（Phase 0–8）](reports/v3/PROGRESS.md)
- [V3 评分规范](docs/v3/SCORING_SPEC_V3.md)、[因子数据字典](docs/v3/FACTOR_DATA_DICTIONARY.md)、[步数去重规则](docs/v3/STEP_DEDUP_RULES.md)
- [V3 Phase 8 自审核](reports/v3/phase-08/self_review.md)、[V3 已知问题清单](reports/v3/phase-08/known_issues.md)
- [部署指南](docs/deployment.md)
- [用户操作指南](docs/user-guide.md)
- [V2.1/V2.5 后续路线](docs/roadmap.md)
- [Phase 7 Web 架构](docs/architecture/phase-7-web.md)
- [Phase 7 前端决策](docs/decisions/0007-phase-7-ui.md)
- [已知问题与 Phase 8 核对](docs/known-issues.md)
- [Phase 3 实际导入报告](reports/phase-03/import_report.md)
- [Apple Health 导入说明](docs/import/apple-health.md)
- [Phase 1 架构说明](docs/architecture/phase-1-skeleton.md)
- [Phase 2 数据层架构](docs/architecture/phase-2-data-layer.md)
- [待解决问题 / 已知限制](docs/known-issues.md)
- [数据模型](docs/data-model/schema.md)
- [备份与恢复](docs/data-model/backup-restore.md)
- [技术栈决策](docs/decisions/0001-tech-stack.md)
- [数据库与幂等决策](docs/decisions/0002-database-schema.md)
- [导入与 source_hash 决策](docs/decisions/0003-import-design.md)
- [Phase 4 指标与基线决策](docs/decisions/0004-phase-4-metrics.md)
- [Phase 5 趋势规则决策](docs/decisions/0005-phase-5-trend-rules.md)
- [Phase 6 AI 边界决策](docs/decisions/0006-ai-boundaries.md)
- [AI 服务与工具边界](docs/ai/architecture.md)
- [V2.0 任务书](docs/V2.0《个人健康系统初步构建》.md)
