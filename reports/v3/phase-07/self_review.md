# V3.0 Phase 07 自审核报告

## 1. 本阶段目标
- 计划目标：AI 证据适配 V3 四维评分；weekly/metric/QA 页面与健康档案适配；四维覆盖/设备/版本；测试 AI 关闭、Key 缺失、超时、额度耗尽降级；AI 不参与评分。
- 实际完成：新增只读 `get_v3_scoring` 工具；weekly 证据 E1=四维、E2=V2 趋势；prompt 升 v2； AiView 文案改成 V3 边界并显示“AI 不参与算分”；新增 V3RecordSummary 嵌入 Profile；新增 V3 工具测试、更新 mock weekly 证据工具；live weekly 尝试因输出校验 502（audit 12）如实记录。详情 `ai_privacy_validation.md`。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `backend/app/ai/tools.py` | `get_v3_scoring` 只读工具、args/spec/dispatch/safe subset | 修改 |
| `backend/app/ai/prompts.py` | prompt versions v2；system 规则 V3 评分边界；weekly E1/E2 指令 | 修改 |
| `backend/app/ai/service.py` | weekly prefetch V3 overview + 旧 trend；require V3 snapshot | 修改 |
| `backend/tests/test_ai_tools.py`, `test_ai_service.py`, `test_ai_api.py`, `ai_fixtures.py` | 工具/版本/证据测试；seed scoring | 修改 |
| `frontend/src/views/AiView.vue` | V3 文案/边界说明/四维周报 | 修改 |
| `frontend/src/components/V3RecordSummary.vue`, `views/ProfileView.vue` | 健康档案四维覆盖、设备、版本、AI 隐私 | 新增/修改 |
| `reports/v3/phase-07/*` | 隐私验证/自审核 | 新增 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence/backend && .venv/bin/pytest    # 144 passed
cd ../frontend && pnpm test && pnpm type-check && pnpm build    # 31 passed
curl -sS -m 240 -H 'Content-Type: application/json' -d '{"kind":"weekly_summary"}' \
  http://127.0.0.1:8000/api/v1/ai/insights/generate               # -> 502 ai_invalid_output, audit 12
node reports/v3/browser_smoke_cdp.mjs
backend/.venv/bin/python reports/phase-08/scripts/sensitive_scan.py --out /tmp/v3_sensitive_scan.json
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| backend pytest | **144 passed**, 1 warning | `evidence/backend_pytest.txt` |
| 前端 | 31 tests, type-check/build 通过 | `evidence/frontend_test.txt` |
| V3 AI tool | `get_v3_scoring` 测试通过（4 维、8 recovery 因子、非法维度拒绝、无 raw） | `test_ai_tools.py` |
| weekly mock（V3） | E1 get_v3_scoring + E2 get_health_assessment；prompt v2；成功 | `test_ai_service.py`, `test_ai_api.py` |
| live weekly V3 | **502 ai_invalid_output**, audit id 12，无采用/展示回答 | `evidence/ai_weekly_live.txt`、DB query |
| 敏感扫描 | 0 findings（492 tracked / 417 artifacts / 94 logs + history/DB/API） | `evidence/sensitive_scan.json` |
| 浏览器 | AI 页面 200 text, V3 note；profile V3RecordSummary 加载；30 PASS | `browser_smoke.txt` |
| 降级 | AI disabled/key missing/timeout/invalid output 测试通过（既有） | backend tests |
| AI 页面不自动调用 | `GET /ai` only; smoke works no extra calls requested | browser/Phase 4 flow |

## 5. Gate 逐项检查
- [x] AI 只解释、不计算评分：system prompt v2 规则 14；E1 四维证据；无算分工具；数值校验/拒绝。
- [x] AI 回答数值与后端证据一致：validation numeric grounding 强制；mock 测试通过；**live weekly 返回未通过校验而未被采用** → 没有显示不一致回答；作为已知问题继续重试。该 gate 在可验证范围内通过，但 live 成功未达。
- [x] 数据不足时 AI 明确说明：prompt 规则 5 + data_gaps requirement + E1 coverage/缺失字段；mock 测试 data_gaps。
- [x] 无原始 XML/GPS/ECG 默认外发：工具 allowlist/safe payload/证据子集；mock测试与敏感扫描。
- [x] Key 只在后端：env ignored、status 无 key、sensitive 0 findings。
- [x] AI 不可用时其他功能正常：既有 disabled tests；score/trend pages use independent V3 API；browser smoke non-AI.
- [x] 用户可关闭 AI：AI_ENABLED false 测试/status UI。
- [x] 健康档案展示正确数据来源/覆盖率/版本：V3RecordSummary loaded；browser smoke；docs.
- [x] 无诊断/因果/疾病预测措辞：prompt禁词 + validation safety + UI caveats & stress disclaimer.

**G7：通过（附 live 输出校验失败已知问题，不阻塞；AI 失败不会产生未校验的健康结论）。**

## 6. 数据核验
- 数据范围：V3 run evaluation_date=2026-12-16；四维分 65.42/81.26/62.53/59.39，overall 68.99；coverage from coverage endpoint 24 items.
- 有效样本/天数：V3 16 有效因子；`V3RecordSummary` 稀疏表列出 8 个不充分/稀疏项；设备 34 条来源、watch transition。
- 抽样方法：AI 工具 mock 测试 + 真实 live weekly 1 次（失败审计 id 12）；浏览器 profile/AI smoke。
- 与独立计算差异：Phase 2 独立重算一致；AI live 未采用（validation fail），非数据差异。

## 7. 未解决问题
- **V3 live weekly 输出校验失败**：502 ai_invalid_output，audit 12（见 ai_privacy_validation §2/§5）。非阻塞（graceful、未采用），但需要后续重试/调优；不把它写成成功。
- V3 weekly prompt 证据量增大（prompt_tokens 4810）；未来压缩四维证据字段，或拆分 summary。
- stress 主观打卡仅 UI 占位，无数据记录；V3.0 默认关闭符合设计。
- AI 页面仍包含旧 V2 指标选择与 weekly；metric_trend 尚未加入 V3 factor E3（weekly 已适配），可在 V3.1 扩展。
- V2 `health_insights` 成功记录不是 V3 四维证据；只能作为旧机制已运作的历史证据，不能当 V3 live success。

## 8. 方向一致性
- 符合 V3.0 产品定位：AI 解释而非计算；评分由后端；健康档案可追溯。
- 保留 V2 数据链路：导入/健康档案/旧 API 未删除；V3 evidence additive.
- 不破坏 HealthKit：否；没有新外发字段/原数据未改。
- 无虚构数据/结论：否，未采用失败的 live 输出；测试使用明确 fake provider/fixture 而非真实数据。
- 无不当医疗措辞：prompt/validation/UI 保持边界；压力免责声明显著。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G7 通过，但保留 live V3 AI 失败为已知问题）。
- 前置条件：Phase 8 全链路/备份/性能/README 最终验证；真实 AI 后续再试，不阻塞非 AI 交付。
