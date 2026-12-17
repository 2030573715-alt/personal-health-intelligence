# Phase 6 实际质量报告：GLM AI 服务与降级

- 日期：2026-12-17
- 阶段：Phase 6（GLM AI 服务）
- **Post-config update（2026-12-17 23:05，最新状态）**：用户自行在项目根 `.env` 配置后端 Key 与 `ZHIPU_MODEL=glm-4.7-flash`；`AI_ENABLED=true`、`configured=true`；Key 不入库/不打印。
- 真实调用：`metric_trend` HTTP API **201 success（审计 id 6）**；service-level 另有 success id 5。`health_insights` 当前 **10 行 = 2 success + 8 failed**（失败含首次 thinking token 上限、provider 1302/1305、grounding 校验）。weekly_summary/health_qa live 在测试时段受 provider 1305 阻塞，mock 覆盖仍通过。
- 完整时间线与后续限制：[live_validation_addendum.md](live_validation_addendum.md)。以下 disabled 章节是配置 Key 前的历史验证，不是当前状态。
- 初版（配置 Key 前）实际环境：`AI_ENABLED=false`、无 Key/模型、`.env` 不存在、外网请求 0、`health_insights` 0；没有虚构 AI 输出。

## 1. 配置 Key 前实际 disabled 状态验证（历史快照）

`ai_disabled_actual_check.txt`：

| 检查 | 实际结果 |
|---|---|
| `GET /api/v1/ai/status` | 200，`enabled=false`, `configured=false`, `model_id=null` |
| `POST /api/v1/ai/insights/generate` | 503，`error.code=ai_disabled`，无 audit id（未调用外部） |
| `POST /api/v1/ai/chat` | 503，`ai_disabled` |
| `GET /api/v1/assessments/overview?window=30` | 200（非 AI 不受影响） |
| `GET /api/v1/metrics/heart_rate/trend?window=30` | 200 |
| `GET /api/v1/metrics/heart_rate/series?window=30` | 200 |
| `health_insights` | 0（配置 Key 前） |
| API Key in `/ai/status` response | false |

- 降级消息明确说明非 AI 的每日指标/基线/趋势评估仍可查看。
- AI 关闭时不构造 Provider、不发 HTTP；不是超时或异常，而是明确的 `ai_disabled` 状态。

## 2. 已实现范围（可测试的 mock 路径）

- 智谱官方 OpenAI 兼容 Chat Completions 接入：`{ZHIPU_BASE_URL}/chat/completions`，`Authorization: Bearer`，`model` 来自 `ZHIPU_MODEL`（不硬编码），`Base URL` 来自 `ZHIPU_BASE_URL`。
- `httpx` Provider：超时、5xx/网络/超时重试、429/额度/认证错误分类；本地滑动窗口限流（每分钟 6 次默认）；token/request id 记录。
- **六个只读工具**：`list_metrics`、`get_metric_summary`、`compare_periods`、`get_health_assessment`、`get_data_coverage`、`get_recent_insights`；无 SQL/file/网络写工具。
- 三种流程：`weekly_summary`（7d）、`metric_trend`（metric+window）、`health_qa`（工具调用 loop）。
- 严格结构化 JSON 输出、evidence ids、数字 grounding、数据不足强制 `data_gaps`、医疗/因果禁词、PII scrub。
- 审计复用 `health_insights`（不新增表/列/迁移），成功/失败都有 request/usage/tool trace/model/prompt version。
- API：`/ai/insights/generate`、`/ai/chat`、`/ai/status`、`/insights`、`/insights/{id}`。

## 3. 自动化验证

- 后端 **131 条测试通过**（新增 52 条；之前 79 条）；前端回归 5 条通过。
- 新增测试分布（Phase 6 合计 52 条；原 49 + live 修复 3）：
  - `test_ai_client.py`：14（HTTP 请求、URL/model/Auth、tool_calls、超时、5xx 重试、429/quota/auth、局部限流、非法响应、thinking 开关、1302/1305 不重试）
  - `test_ai_validation.py`：11（JSON 解析、evidence grounding、数值/未知 id、data_gaps、安全/因果/密钥、渲染）
  - `test_ai_tools.py`：14（allow-list、参数校验、SQL/文件工具拒绝、敏感字段、维度/覆盖、只读）
  - `test_ai_service.py`：8（weekly/metric/QA 成功、工具 loop、AI disabled/not configured、超时失败审计、无效/安全输出、data_gaps 强约束、PII scrub）
  - `test_ai_api.py`：4（disabled 降级非 AI 可用、weekly/metric API、chat tool loop、timeout/invalid 审计）
  - `test_config.py`：新增 1（Key SecretStr 掩码、configured 条件）
- `pytest_phase6.txt` 记录 131 passed；实际 disabled 历史验证另见 `ai_disabled_actual_check.txt`；真实 live 记录见 `live_validation_addendum.md`。
- `alembic check` 无 schema drift；`pip check` 无 broken requirements；compileall 通过。
- mock/fake provider 测试本身不发起真实请求；真实 live smoke 是在用户配置 Key 后、显式通过本地 POST 发起，只发送工具结构化摘要。

## 4. 安全/边界证据

### API Key 与模型配置

- `zhipu_api_key` 为 `SecretStr`；`repr` 和 `model_dump_json` 不包含明文（`test_ai_defaults_are_safe_and_api_key_is_masked`）。
- Key 只在后端 `Settings` 和 `ZhipuClient` 内部使用；HTTP 请求头只在 `ZhipuClient.complete` 中构造；不出现在 API 响应、prompt、审计 JSON 或日志中。
- `ZHIPU_MODEL` 默认为空，无硬编码模型；`GET /api/v1/ai/status` 只显示配置状态/模型 ID，不显示 Key。
- 当前实际 `/ai/status` 响应无 key；`ai_disabled_actual_check.txt` 的 `key_leaked=false`。

### 工具访问

- `test_tool_allowlist_is_exactly_the_read_only_contract`：allow-list 正好六个，无 `execute_sql`、无 `read_file`。
- `test_tool_calls_reject_unknown_tools_sql_and_invalid_arguments`：`execute_sql`/`read_file`、SQL 注入样式的 metric、extra `sql` 字段、非法 window/dimension/limit 都拒绝。
- 工具参数全部 Pydantic `extra=forbid`；无文件/网络写入。
- `test_tool_payloads_have_no_raw_or_sensitive_fields`：返回 payload 递归 guard，包含 raw/key/XML/GPS/ECG 等敏感 key 检查。
- 实际 prompt 没有 raw `<HealthData`、`<?xml`、`trkpt`、`metadata_json`、`source_name`、`device_hardware`、`gpx`、`ecg`；测试断言通过。
- 原始 XML/CDA/ECG/GPX 从不进入 AI 工具或 prompt。

### 数字 grounding 与数据不足

- `test_validate_answer_rejects_fabricated_number` / `...numbers_without_evidence_id` / `...unknown_evidence_id` 通过。
- 允许证据原值及正常四舍五入/绝对值形式；不接受模型自行编造的新数字或单位换算。
- `test_validate_answer_requires_data_gaps_when_evidence_is_insufficient`、`test_weekly_summary_requires_data_gaps_when_overview_is_insufficient` 通过；actual weekly证据（只有 heart_rate）会强制 data_gaps。
- 没有证据的纯说明/请求澄清可以没有数字；有证据时至少一条 observation。
- 数据不足不会写成 0 或正常。

### 医疗/因果/隐私

- 诊断/治疗/药物/处方/疾病词和因果词在 validation 层拒绝；`test_safety_filter_rejects_diagnostic_causal_and_secret_text` 通过。
- PII scrub：email、手机号、坐标、证件号、`我叫/姓名/名字`模式、配置 Key；`test_scrub_question...` 通过。
- QA 只保存 `question_sha256` 和 `question_redacted`，不保存原文问题；ChatPrompt 也不含原文问题以外的证据。
- 固定 caveat：“仅用于个人健康数据回顾，不构成医疗建议；如持续不适，请咨询专业人士”，并注明不推断因果。
- 没有医学分数、诊断结论或因果断言。

## 5. 降级/错误审计

- Provider 超时、5xx、429、额度、认证、局部限流分别映射稳定 code；新增 `ai_model_busy` 对应 provider 1305；用户速率限制 1302 不立即重试；超时/配额/模型繁忙消息明确“已保留非 AI 趋势分析”。
- API 错误返回 `error.code/message` + `details.fallback` + `details.audit_insight_id`（如有失败审计）。
- 失败请求写 `health_insights(status=failed, text=NULL, error_message=...)`，保留 request/evidence/tool trace/usage/error code；验证测试 `test_timeout_records_failed_audit...`、`test_timeout_and_invalid_output_return_degraded_errors_with_audit` 通过。
- 无有效 AI 文本进入成功行；invalid output/safety 拒绝不会伪装成成功。

## 6. 已知限制（必须审阅）

- **真实在线验证状态（post-config）**：`metric_trend` 已通过（id 5/6）；`weekly_summary` / `health_qa` 的真实路径仍待补：weekly 4 次（id 7/8/9/10）被 provider 1305 阻塞；其中 id 8 已完成一轮只读维度工具调用后下一轮遇 1305；health_qa 未继续压测。mock transport/fake provider 覆盖全部三流程。
- **GLM-4.7-Flash 默认开启 thinking**：真实首次调用因此耗尽 800 tokens 并返回 invalid output；已默认发送 `thinking.type=disabled`、默认输出上限 1600、timeout 60。若改用别的模型/账号，可设 `AI_THINKING=default`（兼容不支持该字段的旧模型）或 `enabled`。
- 取决于所配置模型是否支持 OpenAI 兼容 `tools/function calling`；不支持 tools 的模型可能导致 `health_qa` 无效输出。该情况已有清晰错误与 failed 审计；是否启用由用户配置决定。
- 数字 grounding 严格限制 evidence 内数字；模型若擅自单位换算、加总或自行计算派生值会被拒绝。真实调用发现并已修复 coverage 100% 与 reference mean 的 evidence 缺口；后续如需派生统计，应由后端增加工具/字段并继续走 grounding。
- 真实 weekly_summary 曾出现模型连续请求五个只读维度工具；已在 prompt 指向 E1 足够；provider 1305 时仍会清晰降级并保留 failed 审计。
- 没有聊天历史/多轮会话存储；没有自动周报调度；没有 Phase 7 前端 AI 页面。
- `health_insights` 的 `draft`/`stale` 状态保留但本阶段只生成 `success`/`failed`。
- 不做真实疾病诊断或治疗建议；所有输出为统计回顾与一般生活方式建议。
