# 待解决问题 / 已知限制

> 记录截止当前尚未关闭、但不阻塞下一阶段的事项。P7 已获用户确认继续；下列问题保留到后续测试窗口处理，不在 P7 中作为阻塞项。

更新时间：2026-12-17

## Phase 6（GLM AI 服务）待解决问题

| ID | 问题 | 影响 | 当前状态 | 关闭条件 | 是否阻塞 P7 |
|---|---|---|---|---|---|
| P6-KI-01 | `weekly_summary` / `health_qa` 尚未取得真实智谱成功结果；weekly 4 次尝试被 provider 1305（模型当前访问量过大）阻塞，health_qa 未继续；mock/fake provider 测试通过 | 无法宣称两条流程已完成真实在线验收；代码结构测试通过 | 保留，等 provider 可用时重测 | 一次真实 `weekly_summary` 与一次真实 `health_qa` HTTP API 调用成功（201/200，validation passed，health_insights success） | 否 |
| P6-KI-02 | 安全措辞过滤仍有小幅残留：真实 metric_trend 文本出现“无显著偏离 / 不显著”；当前过滤器只覆盖明确的“统计学显著/显著性检验”等短语 | 不影响诊断/因果边界，但统计措辞可以更谨慎 | 保留到后续质量修正 | 扩充 prompt/禁词或人工校验；真实 smoke 文本不使用近似显著性表述 | 否 |
| P6-KI-03 | live 修复后 prompt 版本仍为 `weekly-summary-v1` / `metric-trend-v1` / `health-qa-v1`，新旧 prompt 共用版本号 | 审计无法仅凭版本号区分修复前后 prompt | 保留到后续审计修正 | 升版本到 v2（或记录 prompt hash），同步文档/测试 | 否 |
| P6-KI-04 | `health_insights` 保留了 10 条 live 调试审计：2 success + 8 failed（首次 thinking token 上限、provider 1302/1305、grounding 校验失败） | 看到失败记录不代表当前仍有同样错误 | 真实审计保留，不清空；P6 live addendum 记录 | 后续测试窗口核对/必要时标注；无需在 P7 删除 | 否 |
| P6-KI-05 | `glm-4.7-flash` 默认开启 thinking，已默认 `AI_THINKING=disabled`；provider 1305 属于外部模型容量限制，用户可等待或换模型 | 真实调用可能暂时 503 `ai_model_busy`；非 AI 功能不受影响 | 代码已降级清晰；重新测试待 provider 可用 | provider 可用或用户切换模型；确认 weekly/health_qa 成功 | 否 |

### Phase 6 本次 live 验证现状（供后续重测参考）

- 已成功：真实 `metric_trend` HTTP API 201（审计 id 6）；service-level 另有 success id 5；`validation` 全通过。
- 当前 `health_insights`：10 行 = 2 success + 8 failed。
- 当前 `AI_ENABLED=true`、`configured=true`、`ZHIPU_MODEL=glm-4.7-flash`；Key 仅本地 `.env`，不入库。
- 详细证据：[reports/phase-06/live_validation_addendum.md](../reports/phase-06/live_validation_addendum.md)。
- 后续重测步骤：等 provider 1305 清除后，先 `POST /api/v1/ai/insights/generate {"kind":"weekly_summary"}`，成功后再用短问题测试 tool-calling 的 `POST /api/v1/ai/chat`；观察 validation/usage/finish_reasons，不要连续压测。

### P6 范围内按设计不做、不属于缺陷

- 无聊天历史/多轮会话持久化；无自动周报调度（仅用户主动 POST）；Phase 6 不含 Phase 7 前端（P7 已单独实现，见 [Phase 7 Web 架构](architecture/phase-7-web.md)）。
- 数字 grounding 故意拒绝模型自行换算单位或新增派生值；需要新的派生统计应由后端增工具并补证据。
- AI 默认关闭；未配置 Key 时 AI 接口返回安全降级，非 AI API 不受影响。

## 后续维护

新增待解决问题请使用 ID、影响、状态、关闭条件、是否阻塞当前阶段五个字段。关闭时在本表更新状态并附 commit/证据链接，不直接删除历史记录。
