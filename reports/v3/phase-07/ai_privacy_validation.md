# V3.0 Phase 07 — AI 与隐私验证

- 日期：2026-12-20
- 范围：AI 证据适配 V3 四维评分；AI 页面；健康档案适配；隐私/降级。
- 关键文件：`backend/app/ai/tools.py`（新增只读 `get_v3_scoring`）、`backend/app/ai/prompts.py`（prompt v2）、`backend/app/ai/service.py`（weekly E1=V3 scoring + E2=V2 trend）、`frontend/src/views/AiView.vue`、`frontend/src/components/V3RecordSummary.vue`、`frontend/src/views/ProfileView.vue`。
- 测试证据：`reports/v3/evidence/backend_pytest.txt`（144 passed）、`frontend_test.txt`（31 passed）、`browser_smoke.txt`（30 PASS）、`sensitive_scan.txt`（0 findings）。

## 1. 证据适配

- 新只读工具 `get_v3_scoring(dimension=overall|recovery|exercise|behavior|stress)` 从 `build_overview`/`build_dimension` 返回四维总分/评级/状态、权重、有效/缺失因子数、因子权重覆盖、数据覆盖、因子分/基线/锚点/覆盖/排除原因/解释。
- weekly_summary 的 E1 = `get_v3_scoring(overall)`（V3 当前状态），E2 = `get_health_assessment(overall,7)`（旧趋势证据，只作趋势补充）。旧 get_health_assessment 仍保留兼容/趋势，但 V3 评分唯一依据是 E1。
- prompt 版本从 `*-v1` 升为 **weekly-summary-v2 / metric-trend-v2 / health-qa-v2**（P6-KI-03 的审计版本问题得到修正；README/文档记录 v2）。system prompt 新增：V3 四维评分由后端确定性计算，AI 不得重新计算/修改/编造；不得把“明显异常”写成医学诊断，不得把压力辅助推断当心理测量。
- AiView 文案改为“AI 只解释后端四维评分与趋势证据，不计算、修改或编造分数”；页面首屏显示边界说明。健康档案新增 `V3RecordSummary`：四维评分版本/规则版本、数据截至、充分指标计数、稀疏/不足指标表、设备来源/切换/可比性、AI 启用与隐私提示。
- AI 页面不含旧的五维导航/主标题；旧 API 保留作 legacy 回归。

## 2. 真实线上与 mock

- 真实 live 新尝试（2026-12-20，生产后端）：`POST /api/v1/ai/insights/generate {"kind":"weekly_summary"}` → **HTTP 502 `ai_invalid_output`**；audit insight **id 12** 保存失败审计（prompt_version weekly-summary-v2、provider_request_ids 1、usage total 5343、finish_reason stop；validation 未通过，未采用/未展示回答）。`health_insights` 当前 12 行 = 3 success（旧 metric_trend id5/6、weekly id11）+9 failed。**没有把失败输出当 V3 AI 结论。**
- 已知 `ai_model_busy` 1305 现象此前记录；本次失败是输出校验（invalid output），非 provider 1305。V2 live 成功历史仍可作为旧证据，但 V3 weekly live 仍需后续重试/调优。
- 使用 mock provider 的 AI 测试：`test_ai_service.py`、`test_ai_api.py`、`test_ai_tools.py` 全部通过。新增 `get_v3_scoring` 工具测试；weekly 的 mock 证据工具调用为 E1=get_v3_scoring、E2=get_health_assessment；prompt v2 断言通过。
- AI 关闭/Key 缺失/超时/无效输出均有既有降级测试（test_ai_api/test_ai_service）通过；AI 不可用时非 AI 页面/API 正常。V3 首页不随 AI 状态阻塞。

## 3. 隐私与边界检查

- 工具只读 allow-list（7 个）：`get_metric_summary`、`compare_periods`、`get_health_assessment`、`get_data_coverage`、`get_recent_insights`、`list_metrics`、`get_v3_scoring`；没有 SQL/file/network-write 工具。
- `get_v3_scoring` 只返回分数/基线/覆盖/解释/因子结构；不包含 source_name/device_hardware/device_name、metadata_json、原始 XML、GPS、ECG、逐跳 BPM。`assert_safe_payload` 校验；测试 `get_v3_scoring` 无敏感字段/raw。
- AI 只接受后端 Evidence Builder 生成的 JSON；Q&A 只保存 question_sha256 + question_redacted；原始问题不落库。
- API Key 只在后端 `.env`；`/api/v1/ai/status` 不返回 key；sensitive_scan（492 tracked files、417 artifacts、94 logs；git history、DB text、API responses）**0 findings**。
- 健康档案保留导入批次、数据质量、隐私说明、设备变化与可比性，显示 V3 版本；数据导入接口未变，原数据未修改。
- AI 仍为手动触发；AI 页面打开只读 GET，不调用模型（Phase 7浏览器流程未触发模型）。

## 4. Gate 对照

| G7 项 | 结果/证据 |
|---|---|
| AI 只解释、不计算评分 | system prompt v2 规则 14；V3 evidence E1；禁止算分；mock 测试通过 |
| AI 回答数值与后端证据一致 | validation numeric_grounding 既有强制；mock 测试；**本次 live weekly 输出校验失败（未采用）**，见 §2/known issues |
| 数据不足时 AI 明确说明 | prompt 规则 5、data_gaps_required；weekly mock 有 data_gaps 输出；V3 factor coverage/缺失在 E1 |
| 无原始 XML/GPS/ECG 等默认敏感内容外发 | tools/assert_safe_payload + V3 tool subset；mock prompt 断言；sensitive scan |
| Key 只在后端 | `.env` ignored；status 无 key；sensitive scan 0 findings |
| AI 不可用时其他功能正常 | existing test_ai_disabled + browser smoke non-AI pages；V3 scoring independent |
| 用户可关闭 AI | AI_ENABLED=false 既有测试；前端 status 显示不可用/禁用 |
| 健康档案展示正确来源/覆盖/版本 | V3RecordSummary：algorithm/rule v, coverage 24 items, devices 34 sources + watch transition, AI status；browser smoke wait for sparse table/devices |
| 无诊断、因果或疾病预测措辞 | prompt 禁词 + validation safety；stress disclaimer；scores caveats |

## 5. 未解决
- **V3 live weekly 输出校验失败**：audit id 12，502 `ai_invalid_output`。影响：不能宣称 V3 AI 已取得线上成功。处理：分析模型输出/证据长度（E1 四维较宽），调整 prompt/证据摘要并重试；不采用错误输出。非阻塞（AI 不可用时全系统正常；有 mock 校验）。
- V3 AI 的 weekly E1 + E2 证据量增大（prompt_tokens 4810），模型可能跟随格式能力下降；后续精简 V3 evidence summary。
- `health_qa` V3 未重测 live；旧 V2 live health_qa 有成功 id1 历史，但不是 V3 evidence。
- `docs/known-issues` 需要把 V3 AI live issue 登记为 V3-KI-09。
