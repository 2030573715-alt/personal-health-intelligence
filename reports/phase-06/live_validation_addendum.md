# Phase 6 Post-config Live Validation Addendum

- 时间：2026-12-17 22:55–23:10（Asia/Shanghai）
- 背景：用户自行在项目根 `.env` 配置了后端 `ZHIPU_API_KEY` 和 `ZHIPU_MODEL=glm-4.7-flash`；当前本地 `AI_ENABLED=true`，`/api/v1/ai/status` 返回 `enabled=true, configured=true`。Key 未写入本文/代码/日志/前端。
- 结论：**真实智谱 `metric_trend` 路径已成功**（service-level 审计 id=5，重启后的 HTTP API 审计 id=6）；`weekly_summary` 真实调用在测试时被智谱 `1305`（模型访问量过大）阻塞，仍以 mock/fake provider 测试覆盖。

## 1. Live 发现与修复

| 审计 id | 情况 | 处理 |
|---:|---|---|
| 1 | 首次 metric_trend：`ai_invalid_output`；completion 800（`max_tokens` 上限） | GLM-4.7 默认 thinking 会消耗 completion tokens；后续默认发 `thinking.type=disabled`，并将默认 `AI_MAX_OUTPUT_TOKENS` 提到 1600、`AI_REQUEST_TIMEOUT` 提到 60 |
| 2 | 快速重试后 `ai_rate_limited`，provider code 1302 | 用户速率限制不立即重试；本地留出退避/提示，避免再触发 1302 |
| 3、4 | thinking 关闭后 finish_reason=stop，但输出仍被数字 grounding 拒绝 | 模型把 `coverage_ratio=1.0` 写成 `100%`；已在工具证据加入后端换算的 `coverage_percent`，并加入 reference mean / q1 / q3 / min / max 与统计量口径说明 |
| 5 | 修复后在进程内调用 `AIService.explain_metric` 成功 | 证据 E1/E2、结构化 JSON、数字 grounding、安全过滤全部通过 |
| 6 | 重启后的真实 HTTP API `POST /api/v1/ai/insights/generate` → 201 | `metric_trend` 成功；`usage` prompt 2804 / completion 416 / total 3220，finish_reason=stop |
| 7、8、9、10 | weekly_summary 真实调用 | 7/9/10：智谱 1305；8：模型一轮合法只读工具调用后，下一轮请求被 1305。均已写 failed 审计；非 AI 接口不受影响；id 10 为等待约 5 分钟后的最后一次重试，仍是 1305 |

- 第 3/4 次失败响应中同时发现模型误把 reference median 74.26 称作“均值”、把中位数差写成均值差；为此 prompt 增加严格统计量名称规则，工具加入 `statistic_definitions` 和 reference mean，避免混用（不作为数字 grounding 的替代）。
- 第 3/4 次后加入 `BANNED_OVERCLAIM_TERMS`（仅禁止统计显著性类措辞，不禁止一般“显著”描述）与 `BANNED_OVERCLAIM` 测试。
- 运行中的 uvicorn 已重启加载最新代码；`.env` 非秘密项已更新为 `AI_REQUEST_TIMEOUT=60`、`AI_MAX_OUTPUT_TOKENS=1600`、`AI_THINKING=disabled`（不提交 `.env`）。

## 2. 当前实际数据库状态（截至本次验证）

- `health_insights`：**10 行** = 2 success（id 5、6，均 metric_trend）+ 8 failed（id 1–4、7–10，均保留审计）
- `health_insights` 真实成功文本：2 条 metric_trend；没有伪造的成功 AI 周报/问答
- `/api/v1/ai/status`：200，enabled=true，configured=true
- 真实 HTTP API 成功响应：201，id=6，状态 success，模型 `glm-4.7-flash`，prompt `metric-trend-v1`
- 真实 weekly_summary 尚未成功（provider 1305），不是代码跳过或伪造；status 下行和失败审计已留下

## 3. 真实调用验证范围

| 流程 | mock 测试 | 真实智谱 |
|---|---|---|
| `metric_trend` | 通过 | **通过**（id 5/6，201，校验全通过） |
| `weekly_summary` | 通过 | 尝试 4 次，均被 provider 1305 阻塞；未取得成功文本 |
| `health_qa` + tool call | 通过 | 本次未验证（provider 处于 1305 后没有继续施压） |

- 真实调用只传结构化摘要（心率指标/覆盖/整体周报初始证据）；没有 raw XML/GPS/ECG/设备标识。
- 未将 API Key、原始请求体或 provider 原始错误 body 写入报告/审计/日志。
- 为保护用户免费额度，没有在 1305 时持续重试；等待后仍 1305 时停止 live 压力。
- 下一步：等模型可用时再做 weekly_summary/health_qa 的真实小样本 smoke；代码与 mock 路径已就绪。

## 4. 相关测试（修复后）

- 后端 **131 条通过**（原 79 + Phase 6 原有 49 + live 修复新增 3：thinking default、provider 1302 不重试、provider 1305 busy）；前端 5 条通过。
- 新增/调整检查：tool `coverage_percent` 与 reference mean；`thinking` 默认 disabled / `default` 可省略；`finish_reasons` 审计；provider 1302/1305 不立即重试；safety 统计显著性词。
- 说明：live 发现的修复后仍需等待 provider 可用，再确认 weekly_summary / health_qa 的真实成功；见 `final_verification.txt`。
