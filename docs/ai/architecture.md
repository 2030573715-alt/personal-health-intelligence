# AI 服务与工具边界（Phase 6）

- 代码：`backend/app/ai/`
- API：`POST /api/v1/ai/insights/generate`、`POST /api/v1/ai/chat`、`GET /api/v1/ai/status`
- 洞察列表：`GET /api/v1/insights`、`GET /api/v1/insights/{id}`
- 当前本地环境（2026-12-17 post-config）：`.env` 已配置后端 Key 与 `ZHIPU_MODEL=glm-4.7-flash`，`AI_ENABLED=true`、`/ai/status` 为 `configured=true`；Key 不入库、不写日志/前端。真实 `metric_trend` smoke 已成功，过程与限制见 [live_validation_addendum.md](../../reports/phase-06/live_validation_addendum.md)。
- 官方参考：[智谱 OpenAI 兼容接口](https://docs.bigmodel.cn/cn/guide/develop/openai/introduction.md)、[智谱 API 概览](https://docs.bigmodel.cn/cn/api/introduction.md)。

## 1. 配置

| 环境变量 | 说明 |
|---|---|
| `AI_ENABLED` | 默认 false；关闭时不构造 provider、不发送请求，AI 接口返回 503 降级信息；非 AI 接口不受影响 |
| `ZHIPU_API_KEY` | 仅后端；Settings 使用 `SecretStr`，`repr`/JSON 不显示；不在 API、日志、提示词中出现 |
| `ZHIPU_BASE_URL` | 默认 `https://open.bigmodel.cn/api/paas/v4/`，可配置 |
| `ZHIPU_MODEL` | **无硬编码默认模型**；从环境/账号可用模型配置。为空时 AI 视为未配置 |
| `AI_REQUEST_TIMEOUT` | 默认 60 秒 |
| `AI_MAX_RETRIES` | 默认 2 次重试；指数退避 |
| `AI_RETRY_BACKOFF_SECONDS` | 默认 1 秒基数 |
| `AI_RATE_LIMIT_PER_MINUTE` | 默认 6 次/分钟；进程内滑动窗口 |
| `AI_MAX_OUTPUT_TOKENS` | 默认 1600 |
| `AI_THINKING` | 默认 `disabled`；GLM-4.7 默认启用 thinking 会消耗输出 token。设为 `enabled` 可开启，设为 `default` 则不发送该字段（旧模型兼容） |

启用方式（本地已配置，Key 不入库）：在项目根 `.env` 设置 `AI_ENABLED=true`、`ZHIPU_API_KEY=...`、`ZHIPU_MODEL=...`，重启后端。
不要把 Key 写入前端、Git、提示词或日志。未配置时 `GET /api/v1/ai/status` 会明确返回 `enabled=false, configured=false`。

## 2. Provider

`app/ai/client.py` 的 `ZhipuClient`：

- 使用 `httpx` 直连 `{ZHIPU_BASE_URL}/chat/completions`，`Authorization: Bearer <后端 Key>`。
- 请求体：`model`（配置值）、`messages`、`stream=false`、`temperature=0.2`、`max_tokens`、可选 `tools`（OpenAI 兼容 function tools）。
- 解析 `choices[0].message.content` / `tool_calls` / `usage` / `id`；支持 content 为字符串或文本 parts 列表。
- 超时、5xx、网络错误重试；401/403 不重试；429 依据余额/欠费/额度信息区分 `ai_quota_exhausted`（不重试）与 `ai_rate_limited`；4xx 配置/参数错误不重试。
- 本地滑动窗口限流在每次外部请求前检查；超限返回 `ai_local_rate_limit`，消息清晰提示稍后重试。
- 请求默认发送 `thinking: {"type":"disabled"}`；否则 GLM-4.7 的隐藏思考会占用 completion token。真实智谱首次 live smoke 因此达到 800 token 上限并返回 `ai_invalid_output`；关闭 thinking、提高默认输出上限/timeout 并增添 coverage_percent、reference mean 与统计量口径后，真实 `metric_trend` 成功（审计 id 5/6）。审计记录保留 `finish_reasons`。
- Provider 原始错误信息/user prompt/API Key 不写日志、不直接回给 API 调用方。
- 没有自动后台/定时请求：只有用户调用 POST 接口才可能触发。

## 3. 只读健康数据工具层

`app/ai/tools.py` 的 `HealthToolRegistry`：

| 工具 | 输入 |
|---|---|
| `list_metrics` | 无参数 |
| `get_metric_summary` | `metric`（注册表 key）、`window`（7/30/90/365） |
| `compare_periods` | 同上 |
| `get_health_assessment` | `dimension`（heart/sleep/fitness/activity/vitality/overall）、`window` |
| `get_data_coverage` | `metric`、`window` |
| `get_recent_insights` | `limit`（1–10） |

安全属性：

- allow-list 固定；未知工具名、类似 `execute_sql`/`read_file` 的调用直接 `tool_not_allowed`，不会执行。
- 参数 Pydantic 校验且 `extra="forbid"`；metric/window/dimension 仅接受注册值；SQL 注入样式字符串失败为 `tool_invalid_arguments`。
- 只有只读 SELECT/已有分析服务；没有文件系统、SQL 执行器、网络请求或写接口。
- 工具结果是**必要结构化摘要**：当前/参考/基线的中位数、分位数、有效天、样本数、偏离、标签、coverage、阈值等；不包含日/原始值数组、XML、GPS/GPX、ECG、逐跳 BPM、metadata、设备唯一标识、原始来源名/路径。
- 工具结果返回前递归检查敏感键（`metadata_json`、`gpx`、`ecg`、`gps`、`source_name` 等）；输出模型可见证据在 prompt 中仅为这些结构摘要。
- 模型工具调用最多 4 轮、累计最多 12 个工具调用；非法调用结果以错误对象返回给模型并写审计，不授予数据访问。

## 4. 三种流程

1. **weekly_summary**：后端先调用 `get_health_assessment("overall","7")` 作为 E1，注入 system+user prompt；模型生成周报。仅 7 天窗口。
2. **metric_trend(metric, window)**：后端先调用 `get_metric_summary` 为 E1、`get_data_coverage` 为 E2；解释当前 vs 参考周期、基线偏离、方向与数据不足。
3. **health_qa(question)**：模型可用工具自行取结构化证据；没有证据不得回答个人健康数值；工具调用后结果作为 E<编号>注入后续消息。

Prompt 版本：`weekly-summary-v1`、`metric-trend-v1`、`health-qa-v1`。
system prompt 明确要求：只用证据、不编造数字、区分观察/可能解释/建议、不做诊断/治疗/处方、不将相关性写成因果、数据不足必须 `data_gaps`、含数字 claim 必须带 evidence_ids、只输出 JSON。

## 5. 输出校验

`app/ai/validation.py`：

- 响应 JSON 结构（Pydantic，`extra=forbid`）：
  - `summary`: `{text, evidence_ids}`
  - `observations` / `interpretation` / `suggestions`: 同样 claim 列表
  - `data_gaps`: 字符串列表
- 支持去除 Markdown code fence；非 JSON/缺字段/未知字段 → `ai_invalid_output`（不采用）。
- **数字 grounding**：claim 中每个数字必须能在所引用 evidence_ids 的证据里找到（允许正常的 0–4 位四舍五入、绝对值形式）；无 evidence_ids 的数字、未知 evidence_id、编造数字都拒绝。
- **证据不足**：证据含 insufficient_data/partial/缺失/不足指标时，`data_gaps` 必须非空；有证据时必须至少一条 observation。
- **安全过滤**：禁“诊断/确诊/患有/疾病/治疗/用药/服药/停药/剂量/处方/手术/治愈/癌/糖尿病/高血压/心脏病”等诊断/治疗断言；禁“导致/引起/造成/归因于/证明”等因果断言；禁原 XML 标记/私钥/配置 API Key 出现在输出。命中 → `ai_safety_rejected`。
- 固定输出 caveat：`本内容基于后端结构化统计并由 AI 辅助生成，仅用于个人健康数据回顾，不构成医疗建议……`；并注明“统计描述，不推断因果”。
- AI 文本受验证后才进入 `text`；`structured_answer` 同时保存在 `evidence_json`。
- 不产生 0–100 健康分；不把 AI 当成诊断。

## 6. 审计

复用 `health_insights`（无 schema 变更）：

- `insight_type`: `weekly_summary` / `metric_trend` / `health_qa`
- `status`: `success` / `failed`（`draft`/`stale` 仍保留给后续 UI 生命周期）
- `model_id`, `prompt_version`, `generated_at`, `error_message`, `assessment_id`, `metric`, `period_start/end`
- `text`: 通过校验的结构化回答渲染文本（失败时为 null）
- `evidence_json` 含：
  - `request_id`, `request_status`, `purpose`, `model_id`, `prompt_version`
  - `tool_calls`（工具名/参数/evidence_id/来源 backend_prefetch|model/ok/error_code）
  - `allowed_tool_names`
  - `evidence`（模型实际见到的 E1… 摘要范围）
  - `usage`、`provider_request_ids`、`latency_ms`
  - `structured_answer`、`validation`
  - QA 的 `question_sha256`、`question_redacted`（不保存原文问题）
- Provider 失败（超时、额度、429、无效输出、安全拒绝）写 failed 行并保留错误码/工具轨迹；API 返回明确降级消息及 `details.audit_insight_id`。
- 不在日志/API/响应中返回 API Key 或 provider 原始 body；错误消息是固定中文安全文案。

## 7. 降级

| 情况 | HTTP/错误 |
|---|---|
| AI 关闭 | 503 `ai_disabled`；说明非 AI 功能可用 |
| 缺 Key/模型 | 503 `ai_not_configured` |
| 本地限流 / 上游 429 | 429 或 503/429 对应 `ai_local_rate_limit` / `ai_rate_limited`，带 retry_after（如可得） |
| 模型访问量过大（provider 1305） | 503 `ai_model_busy`，明确提示稍后重试 |
| 额度耗尽 | 503 `ai_quota_exhausted` |
| 超时 | 504 `ai_timeout` |
| 上游/网络错误 | 503 `ai_upstream_error` / `ai_network_error` |
| 输出格式/grounding 失败 | 502 `ai_invalid_output` |
| 安全断言/敏感输出 | 422 `ai_safety_rejected` |

所有降级响应包含 `details.fallback`，说明每日指标/个人基线/趋势评估仍可正常使用；非 AI 接口不依赖任何 AI 配置。失败请求的 failed 审计行不含文本回答。

## 8. 验证与当前限制

- 2026-12-17 用户配置 Key 后已做真实 live smoke：`metric_trend` 成功（审计 id 5/6，HTTP 201）；weekly_summary 当时被 provider 1305 阻塞，health_qa live 未在 1305 后继续施压。mock/fake provider 测试覆盖三条流程；详细时间线见 [live_validation_addendum.md](../../reports/phase-06/live_validation_addendum.md)。
- `health_insights` 实际库截至该 addendum 为 10 行（2 success + 8 failed，失败含首次 thinking 上限、临时 429/1305、grounding 校验失败）；没有伪造成功周报/问答。
- 测试覆盖：URL/模型/Authorization/超时/5xx 重试/429 配额/auth、本地限流、provider 1302/1305；工具 allow-list、参数校验、SQL/文件工具拒绝、无敏感字段；数字 grounding、data_gaps、禁词、PII scrub；weekly/metric/QA 成功与失败审计；AI disabled 时非 AI 仍可用。
- 未实现 Phase 7 前端 AI 页面；未实现真实 AI 调用日志文件/外部审计系统；没有自动周报调度（仅用户主动 POST）。
- **真实 weekly_summary / health_qa 仍需在 provider 可用时补做 live smoke**；该限制不改变 mock 测试通过的实现结论。
