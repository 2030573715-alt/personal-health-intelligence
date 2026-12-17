# 0006 Phase 6 AI 接入与只读工具边界

- 日期：2026-12-17
- 状态：已接受（Phase 6 基线）
- 相关：[AI 服务与工具边界](../ai/architecture.md)

## 决定

1. 使用智谱官方 OpenAI 兼容 Chat Completions 端点，Base URL 和模型 ID 从后端环境变量配置；模型 ID 无硬编码默认值，Key 为后端 `SecretStr`。AI 默认关闭；本地 2026-12-17 配置 Key 后已做 `metric_trend` live smoke（成功），Key 不入库。
2. 通过 `httpx` 直连；超时、重试退避、进程内滑动窗口限流、上游 429/额度/认证错误分类，不把 provider body/Key 暴露到 API/log。
3. AI 只可见六个固定只读工具：`list_metrics`、`get_metric_summary`、`compare_periods`、`get_health_assessment`、`get_data_coverage`、`get_recent_insights`；无 SQL/file/network write 工具；全部参数校验并限制调用轮次。
4. 工具输出是必要结构化摘要，不含原始 XML/GPS/ECG/逐跳 BPM/设备唯一标识；发送前私有字段守卫。问题文本先做 email/phone/坐标/证件号/姓名模式及 API Key scrub。
5. 使用版本化 prompt（weekly-summary-v1、metric-trend-v1、health-qa-v1）；模型必须输出严格 JSON，区分观察/可能解释/一般生活方式建议/数据不足；所有数值必须由 evidence_ids grounding，不足时 data_gaps 非空。
6. 拒绝诊断/治疗/用药/处方/疾病类断言及因果措辞；不产生 0–100 健康分；不将相关性写成因果。
7. 复用 `health_insights` 作为成功与失败审计表（不新增表/列/迁移），保存 model、prompt version、request/tool trace、evidence scope、usage、validation、redacted question/hash 等。
8. 仅用户触发 POST；不做自动后台请求；AI 关闭/未配置/超时/额度耗尽/输出校验失败时给出明确降级，非 AI 接口保持可用。
9. 真实 live 验证：2026-12-17 配 Key 后用 `metric_trend` 成功（审计 id 5/6）；发现并修复 thinking token 上限、coverage_percent/reference mean 证据与统计量口径；weekly/health_qa 的 live 在测试时段因为 provider 1305 暂未成功，mock 已测。

## 理由

- 后端工具层+参数校验+数字 grounding 能在结构上限制模型，而不能仅依赖 prompt 约束。
- `health_insights` 已有状态/证据/模型/提示词字段，复用可避免 Phase 6 引入额外迁移面；失败行保留审计而不污染成功洞察。
- 数字 grounding 和 data_gaps 规则直接对应 G6 的“数值可对应、数据不足要说明、不诊断/不因果”。
