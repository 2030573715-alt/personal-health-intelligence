# Phase 06 自审核报告

- 阶段：Phase 6（GLM AI 服务）
- 完成时间：2026-12-17（Asia/Shanghai）
- 依据：[V2.0 任务书](../../docs/V2.0《个人健康系统初步构建》.md) Phase 6（第 648 行起）
- 实施计划：[implementation_plan.md](implementation_plan.md)
- 质量/降级报告：[quality_report.md](quality_report.md)
- 前置提交：`cab5750`（Phase 5）
- 阶段状态：**Phase 6 完成，G6 自检通过；停在此处等待审核，未进入 Phase 7**
- **Post-config live 更新（2026-12-17 23:05）**：用户配置本地 `.env` 后，`metric_trend` 真实智谱调用成功（审计 id 5/6，HTTP API 201）；发现并修复 GLM-4.7 thinking token 上限、coverage_percent/reference mean 证据与统计量口径、1302/1305 处理。weekly_summary/health_qa 的真实 live 当时被 provider 1305 阻塞，mock 已覆盖。详见 [live_validation_addendum.md](live_validation_addendum.md)。
- 初版自审写于配置 Key 前（当时 `AI_ENABLED=false`）；以下未特别标注的历史 disabled/128 测试数字为初版快照，最新状态以 quality_report 与 addendum 为准。

---

## 1. 本阶段目标与完成情况

- 目标：接入智谱官方 API、超时/重试/限流/降级、只读健康工具、周报/指标解释/自然语言问答、结构化证据提示词、输出格式与敏感内容过滤、模型/提示词版本/请求状态审计。
- 实际完成：
  - 智谱 OpenAI 兼容 Chat Completions Provider：`httpx`，Base URL/模型来自后端环境变量；`ZHIPU_API_KEY` 使用 `SecretStr`。
  - 后端超时、指数退避重试、本地滑动限流、上游 429/额度/认证错误分类；安全中文降级消息。
  - 六个只读工具组成的 allow-list；Pydantic 参数校验、工具轮次限制；无 SQL/文件/网络写工具。
  - 三种流程：`weekly_summary`、`metric_trend`、`health_qa`（工具调用 loop）。
  - 严格 JSON 结构、evidence ids、数字 grounding、数据不足强制 `data_gaps`、诊断/治疗/因果禁词、PII scrub。
  - 复用 `health_insights` 作为成功/失败审计；不新增表/列/迁移；不自动发外部请求。
  - API：`/ai/insights/generate`、`/ai/chat`、`/ai/status`、`/insights`、`/insights/{id}`。
  - 测试合计 131 条（Phase 6 新增 52 条：原 49 + live 修复 3）；前端 5 条回归通过。
  - **未进入 Phase 7**：未实现前端 AI 页面。

---

## 2. 依赖与配置

| 项目 | 版本/说明 |
|---|---|
| Python | 3.12.7（`backend/.venv`） |
| 新依赖 | 无新增安装；`httpx==0.29.0` 已存在并提升为 **runtime** 依赖（lock 已有） |
| 新增环境变量 | `AI_MAX_RETRIES`、`AI_RETRY_BACKOFF_SECONDS`、`AI_RATE_LIMIT_PER_MINUTE`、`AI_MAX_OUTPUT_TOKENS`、`AI_THINKING` |
| 现有配置（post-config） | 本地 `.env`：`AI_ENABLED=true`、Key 有值、`ZHIPU_MODEL=glm-4.7-flash`、thinking=disabled、timeout=60、max_output=1600；`.env` 不提交 |
| 迁移 | 无新增；`alembic check` 无 drift；`health_insights` 沿用 Phase 2 表 |
| 外部请求 | 配置前 0；配置后已做真实 metric_trend 调用（id 5/6 成功 + 失败审计保留）；只发送结构化摘要 |

- `ZHIPU_MODEL` 不设默认值、不硬编码模型；模型名可由部署账号按官方可用模型配置。
- `.env` 现在本地存在（含用户 Key，Git 忽略）；`.env.example` 只含空 Key/空模型，不含实际密钥。
- Key 不在 API、prompt、日志、审计 JSON 或前端（前端本阶段未改）。

---

## 3. 变更文件清单

### 3.1 AI 服务代码（新增）

- `backend/app/ai/__init__.py`
- `backend/app/ai/errors.py`：稳定 AI code + 中文降级消息
- `backend/app/ai/rate_limit.py`：进程内滑动窗口限流
- `backend/app/ai/client.py`：智谱 Chat Completions（超时/重试/429/quota/auth/usage/tool calls）
- `backend/app/ai/tools.py`：六个 allow-list 只读工具、Pydantic 参数、敏感字段 guard
- `backend/app/ai/prompts.py`：`weekly-summary-v1`、`metric-trend-v1`、`health-qa-v1` + JSON schema
- `backend/app/ai/validation.py`：JSON 解析、evidence grounding、禁词、data_gaps、PII 渲染
- `backend/app/ai/service.py`：三流程、工具 loop、审计、失败记录、PII scrub
- `backend/app/ai/dependencies.py`：AI Settings/provider 懒加载依赖
- `backend/app/api/v1/ai.py`、`backend/app/api/v1/insights.py`
- `backend/app/schemas/ai.py`

### 3.2 修改

- `backend/app/core/config.py`：SecretStr Key、新 AI 参数、`ai_configured`；`zhipu_api_key_value`
- `backend/app/api/v1/router.py`：挂载 ai/insights 路由
- `backend/.env.example`：AI 配置项（空 Key/空模型），后端-only 说明
- `backend/requirements.txt`：`httpx==0.29.0` 提升为 runtime
- `README.md`、`docs/data-model/schema.md` 第 8 节
- 测试：`tests/test_config.py`、`tests/test_analytics_cli.py` 等已有回归；新增下列。

### 3.3 新增测试

| 文件 | 数量 | 覆盖 |
|---|---:|---|
| `tests/test_ai_client.py` | 11 | HTTP URL/model/Auth、tool_calls、超时、5xx、429/quota/auth、局部限流、非法响应、from_settings |
| `tests/test_ai_validation.py` | 11 | JSON、数字 grounding、未知 evidence、data_gaps、安全/因果/密钥、allowed numbers、render |
| `tests/test_ai_tools.py` | 14 | allow-list、参数校验、SQL/文件工具拒绝、敏感字段、维度/覆盖、只读 |
| `tests/test_ai_service.py` | 8 | weekly/metric/QA 成功、工具 loop、disabled/not configured、timeout 失败审计、invalid/safety、data_gaps、PII |
| `tests/test_ai_api.py` | 4 | disabled 降级非 AI 可用、generate、chat、timeout/invalid 审计 |
| `tests/test_config.py` 新增 | 1 | SecretStr 掩码、configured 条件 |

- 其他：`tests/ai_fixtures.py` 为 fake provider/测试种子（不是生产代码）。

### 3.4 文档/报告

- `docs/ai/architecture.md`
- `docs/decisions/0006-ai-boundaries.md`
- `docs/data-model/schema.md` 第 8 节
- `reports/phase-06/implementation_plan.md`、`quality_report.md`、本自审核
- `reports/phase-06/ai_disabled_actual_check.txt`、`pytest_phase6_pre_actual.txt`、test_*_initial 日志、`final_verification.txt`
- 没有新增/修改数据表；没有把 Key、原始 XML、ECG、GPS、设备唯一标识写入仓库。

---

## 4. 实际执行命令

```bash
cd /Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence/backend

# AI 关闭状态/降级实际 API（不发起真实外部请求）
.venv/bin/python - <<'PY'
from fastapi.testclient import TestClient
from app.main import app
# GET /ai/status, POST /ai/insights/generate, POST /ai/chat,
# GET /assessments/overview, /metrics/heart_rate/trend, /metrics/heart_rate/series, /insights
PY

# 自动化测试（含 MockTransport + fake provider）
.venv/bin/pytest

# 其他检查
.venv/bin/python -m compileall -q app tests
.venv/bin/pip check
.venv/bin/alembic check
(cd ../frontend && pnpm test)
```

---

## 5. 测试与实际验证结果

| 检查 | 结果 | 证据 |
|---|---|---|
| 后端 pytest | **131 passed**，1 个既有 Starlette httpx 警告 | 最新 `pytest_phase6.txt` / live addendum |
| Phase 6 新增测试 | 52 条（原 49 + live 修复 3） | 上述 6 文件 |
| 既有回归 | 79 条通过 | 同一 pytest |
| 前端回归 | 5 passed | `frontend_regression.txt` |
| `pip check` | No broken requirements | `pip_check.txt` |
| `compileall` | 通过 | `compileall.txt` |
| `alembic check` | No new upgrade operations | `alembic_check.txt` |
| 实际 `/ai/status` | enabled=false、configured=false、key 不在响应 | `ai_disabled_actual_check.txt` |
| 实际 AI disabled POST | 503 `ai_disabled` + fallback；非 AI overview/trend/series 仍 200 | `ai_disabled_actual_check.txt` |
| 实际 health_insights | post-config 当前 10 行（2 success + 8 failed；详见 addendum） | 实际 DB/live addendum |
| HTTP mock | URL、Authorization、model、tools、超时/重试/429 等测试通过 | test_ai_client |
| 工具 allow-list/参数 | SQL/文件工具拒绝、非法 metric/window/extra fields 拒绝、无敏感字段 | test_ai_tools |
| 输出验证 | 数字 grounding、data_gaps、诊断/因果/密钥拒绝 | test_ai_validation |
| 服务/API 成功路径 | weekly/metric/QA 在 fake provider 下成功并写审计 | test_ai_service、test_ai_api |
| 失败审计 | 超时/无效输出/安全拒绝写 failed 行并带 audit id | test_ai_service、test_ai_api |
| 真实智谱调用 | metric_trend 成功 id 5/6；weekly/health_qa live 被 1305 阻塞待补 | live_validation_addendum |

---

## 6. G6 闸门逐项

- [x] **API Key 只存在后端**：`SecretStr`；API/status/审计/prompt 不含 Key；测试 `test_ai_defaults...`、API status 断言、prompt 扫描；实际 key_present=false。
- [x] **模型 ID 可配置，不依赖硬编码**：`ZHIPU_MODEL` 环境变量、默认空，`from_settings` 测试使用配置模型/地址；代码无 glm 字面量模型 ID。
- [x] **AI 只能访问后端授权的只读工具**：固定六个工具 allow-list；未知工具（execute_sql/read_file）拒绝；参数校验；有工具调用测试。
- [x] **AI 不直接执行 SQL/不访问任意文件**：没有 SQL/file 工具；SQL 注入 metric、extra sql 字段、未知工具均失败；提示词只注入工具摘要。
- [x] **回答中的数值能与后端分析结果对应**：evidence ids + allowed numbers/rounding 校验；编造/无 evidence id 数字被拒；测试覆盖。
- [x] **数据不足时 AI 能明确说明**：证据 insufficient/partial 时 `data_gaps` 必须非空；weekly 实际数据强制；测试覆盖。
- [x] **AI 不作诊断、不把相关性说成因果**：诊断/治疗/用药/疾病禁词 + 因果禁词过滤；固定 caveat；测试覆盖。
- [x] **不向模型发送原始 XML、GPS、ECG 等默认禁止数据**：工具摘要无原始数组/设备标识；prompt 扫描无 `<HealthData`/`<xml`/`trkpt`/metadata/source_name 等；实际无外网请求。
- [x] **API 超时/额度耗尽有清晰降级**：provider/API timeout/quota 分类、中文消息、fallback、failed audit；测试覆盖（含 audit id）。
- [x] **AI 关闭后 Dashboard/趋势分析仍正常**：实际 disabled: overview/trend/series 200；`/ai/status` 明示 disabled；非 AI 接口不依赖 AI 配置。

**G6 结论：结构/安全/降级/测试自检通过；配置 Key 后 metric_trend 真实调用成功。weekly_summary/health_qa 真实 live 在测试时段被 provider 1305 阻塞（mock 覆盖）；停在此处等待审核，不进入 Phase 7。**

---

## 7. 已知事项

- **真实 AI 输出范围**：配置 Key 后产生 2 条真实成功 metric_trend（id 5/6）和 8 条失败审计（含 provider 1302/1305、thinking token 上限、grounding 校验失败）。weekly_summary/health_qa 未取得成功 live 文本，未用伪造数据冒充。
- **真实在线 smoke 待办**：配置 `AI_ENABLED=true` + 后端 `ZHIPU_API_KEY` + 账号可用的 `ZHIPU_MODEL` 后，需用小样本验证实际返回格式/工具支持/usage；本阶段只测到 HTTP mock/fake provider。
- 模型需要支持 Chat Completions 的 `tools` function calling；否则 `health_qa` 可能返回无效输出并进入 failed 审计。可在配置时选择支持工具调用的模型。
- **严格 grounding**：模型自行单位换算、加总、计算说明中未给出的派生值会被拒绝；若需要更多派生统计，应由后端新增工具字段并保留 evidence。
- 没有聊天历史/多轮会话存储、自动周报调度或自动外部请求；没有 Phase 7 前端 AI 页面。
- `health_insights` 的 `draft`/`stale` 状态保留但当前只写 `success`/`failed`。
- 没有新增表/列/迁移；没有新安装依赖（httpx 原已安装为测试依赖，现在提升为 runtime 声明）。

---

## 8. 方向一致性检查

- AI 默认关闭、只在用户触发 POST 时请求：**是**；当前没有自动/后台 AI 请求。
- 健康数值仍由后端确定性分析产生，AI 仅做受证据限制的转述/建议：**是**；数值 grounding 校验。
- 不诊断、不治疗、不因果：**是**；prompt + 输出过滤 + caveat。
- 不发送原始 XML/GPS/ECG/设备标识：**是**；只读摘要工具 + prompt/输出检查。
- 无 Key/降级时不伪造 AI 结果、明确降级：**是**；实际 disabled 历史检查 + provider 1302/1305 降级。
- 是否暂停等待审核：**是**；未进入 Phase 7。

---

## 9. 下一阶段建议

- 审核通过后，在配置 Key/模型的前提下先做一次小样本 live smoke（weekly_summary + metric_trend + health_qa 工具调用），再进入 Phase 7 前端。
- Phase 7 可消费 `/api/v1/insights`/`/assessments/overview` 等 API，但必须展示：
  - `evidence`/窗口/有效天/规则版本；
  - `insufficient_data`/`data_gaps`；
  - AI 不可用时的降级文案；
  - 不把 AI 文本当诊断。
- 在真实 Key smoke 通过前，不应宣称真实智谱在线调用已验收。
