# Phase 6 实施计划：GLM AI 服务

- 依据：`docs/V2.0《个人健康系统初步构建》.md` Phase 6（第 648 行起）
- 起始提交：`cab5750`（Phase 5）
- 范围：服务端 AI 接入、工具边界、验证与审计；不实现 Phase 7 前端页面。
- 当前环境：`AI_ENABLED=false`、`ZHIPU_API_KEY` 未配置、`ZHIPU_MODEL` 为空；真实外网调用暂不执行。

## 1. 配置与 Provider

- 环境变量：`AI_ENABLED`、`ZHIPU_API_KEY`（`SecretStr`，仅后端）、`ZHIPU_BASE_URL`、`ZHIPU_MODEL`（不硬编码）、`AI_REQUEST_TIMEOUT`。
- 新增可配置项：`AI_MAX_RETRIES`、`AI_RETRY_BACKOFF_SECONDS`、`AI_RATE_LIMIT_PER_MINUTE`、`AI_MAX_OUTPUT_TOKENS`。
- Provider：用 `httpx` 直接调用智谱官方 OpenAI 兼容 Chat Completions 端点
  `{ZHIPU_BASE_URL}/chat/completions`（默认 base URL 已是官方地址；路径/模型/Key 都可由后端配置）。
- 超时 + 指数退避重试；本地滑动窗口限流 + 上游 429；对 5xx/网络/超时重试，对 401/403/quota 不重试。
- 错误映射：`ai_disabled` / `ai_not_configured` / `ai_timeout` / `ai_rate_limited` / `ai_local_rate_limit` / `ai_quota_exhausted` / `ai_auth_error` / `ai_invalid_response` / `ai_invalid_output` / `ai_safety_rejected` 等稳定 code。
- 任何失败都以清晰中文降级消息返回；不返回 provider 原始 body、不泄露 API Key；非 AI 接口保持可用。

## 2. 只读健康数据工具层

固定 allow-list：

- `list_metrics`
- `get_metric_summary(metric, window)`
- `compare_periods(metric, window)`
- `get_health_assessment(dimension, window)`
- `get_data_coverage(metric, window)`
- `get_recent_insights(limit)`

约束：
- 参数用 Pydantic 模型校验，`extra="forbid"`；metric/window/dimension 仅接受注册表值。
- 没有 SQL/file/网络写工具；工具只读 SQLAlchemy SELECT 与既有分析服务。
- 工具输出只包含必要结构化摘要；不包含 raw XML、GPS/GPX、ECG、逐跳 BPM、metadata、设备硬件/来源或文件路径。
- 工具结果再做敏感 key 递归检查。
- 模型一次最多 4 轮工具调用、最多 12 个工具调用；未知/非法工具调用只得到错误对象，不会执行。

## 3. 三种 AI 交互

1. **weekly_summary**：注入 `get_health_assessment("overall","7")` 的 E1 证据，生成周报/综合摘要。
2. **metric_trend(metric, window)**：注入 `get_metric_summary` (E1) + `get_data_coverage` (E2)，解释当前/参考/基线偏离。
3. **health_qa(question)**：模型可通过 allow-list 工具取得个人数据后回答；不得直接编造。
- 所有流程使用 system prompt（规则）+ versioned instruction；`weekly-summary-v1`、`metric-trend-v1`、`health-qa-v1`。
- 仅用户通过 `POST /api/v1/ai/insights/generate` / `POST /api/v1/ai/chat` 触发，无自动定时请求。

## 4. 输出格式与安全验证

要求模型输出 JSON：`summary`、`observations`、`interpretation`、`suggestions`、`data_gaps`；claim 带 evidence_ids。
- Pydantic 解析；支持代码围栏 JSON，但非 JSON 输出视为 `ai_invalid_output`。
- 数字 grounding：claim 中数字必须来自对应 E 证据（允许正常四舍五入/绝对值形式）；未知 E id、没有 evidence id 的数字、编造数字拒绝。
- 数据不足：证据含 insufficient/partial/缺失指标时，`data_gaps` 必须非空；并至少有一条 observation（有证据时）。
- 安全过滤：禁“诊断/确诊/患有/疾病/治疗/用药/处方/剂量”等医疗断言；禁“导致/引起/造成/归因于/证明”等因果断言；禁原 XML 标记/私钥/配置的密钥出现在输出。
- 输出后统一用固定 caveat 声明统计属性，不把 AI 文本当医学结论/因果证明。

## 5. 审计与错误

- 复用 `health_insights` 表（不增表/列/迁移）：
  - `insight_type` = weekly_summary / metric_trend / health_qa；
  - `status` = success / failed；
  - 字段：model_id、prompt_version、generated_at、error_message、assessment_id、period_start/end、metric；
  - evidence_json：request_id、request_status、purpose、tool_calls（含 allow-list/参数/evidence id/错误）、evidence、usage、provider_request_ids、latency_ms、structured_answer、validation、question_redacted/hash（QA）。
- 成功：text = 校验后结构化回答的固定渲染，evidence = 审计数据。
- 失败：仍写 failed HealthInsight（error_code、audit id、usage、tool trace），text=None，error_message 为用户安全消息；不保存原文问题，仅保存 redacted/hash。
- PII scrub：email/phone/坐标/身份证号/姓名模式与配置的 API key；工具证据本来就不含设备唯一标识。

## 6. API / 测试 / 交付

- API：
  - `POST /api/v1/ai/insights/generate`（weekly_summary / metric_trend）
  - `POST /api/v1/ai/chat`
  - `GET /api/v1/ai/status`（不含 key）
  - `GET /api/v1/insights`、`GET /api/v1/insights/{id}`
- 主要测试：
  - `httpx.MockTransport` 测试 URL/模型/Key 头、tool_calls、超时/5xx 重试、429/quota/auth、局部限流；
  - 工具层测试 allow-list、参数校验、SQL/文件工具拒绝、无敏感字段；
  - 验证层测试 JSON、数字 grounding、evidence id、data_gaps、安全/因果禁用词、PII scrub；
  - 用 fake provider 走通 weekly/metric/QA（tool call + final）、失败/无效输出审计、AI disabled/not configured；
  - API 契约测试 201/200/503/504/502、non-AI 保持可用、`/ai/status` 不含密钥。
- 文档：`docs/ai/architecture.md`、`docs/decisions/0006-ai-boundaries.md`、`docs/data-model/schema.md` 第 8 节、README。
- 实际环境无 Key：只做 AI disabled 实际 API 验证与非 AI 回归；不做外部请求、不创建真实 AI 文本。
- 完成后停在 Phase 6，等待 G6 审核；不进入 Phase 7。
