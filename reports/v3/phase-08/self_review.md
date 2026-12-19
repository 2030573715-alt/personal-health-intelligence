# V3.0 Phase 08 自审核报告

## 1. 本阶段目标
- 计划目标：全链路回归（当前真实数据/导入→日汇总→基线→评分→趋势→首页/AI）、独立抽样核验、空/稀疏/异常/重复导入与 AI 失败、桌面/手机性能、备份恢复、README/使用/算法文档、已知问题/后续路线。
- 实际完成：完成 V3 全链路回归并记录；评分独立核验通过；`/v3/*` API 全量通过；V3 浏览器 smoke 30 PASS（1440/390）；实际 backup→删除全部 scoring 表→restore→重启（counts/integrity 一致）；sensitive scan 0 findings；144 backend / 31 frontend tests、type-check/build 通过；完成 V3 文档、README 更新、known issues、路线与报告。V3.0 MVP 交付待用户审核。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `reports/v3/phase-08/e2e_report.md` | 全链路回归报告与 G8 对照 | 新增 |
| `reports/v3/phase-08/performance_report.md` | 性能/构建/接口耗时 | 新增 |
| `reports/v3/phase-08/known_issues.md` | 最终已知问题摘要（链接 docs/known-issues.md） | 新增 |
| `reports/v3/phase-08/self_review.md` | 本报告 | 新增 |
| `reports/v3/evidence/*` | V3 浏览器/测试/扫描/备份/真实 AI 尝试证据 | 新增 |
| `docs/known-issues.md` | V3 最终问题清单（V3-KI-01..11 状态） | 修改 |
| `reports/v3/PROGRESS.md` | Phase 0–8 全部完成/每 Gate 报告 | 修改 |
| `README.md`, `docs/deployment.md`, `docs/user-guide.md`, `docs/roadmap.md` | V3 启动/验证/用户指南/后续路线更新 | 修改 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence/backend
.venv/bin/python -m app.analytics.cli rebuild        # 6.84s；含 V3 scoring
.venv/bin/pytest                                    # 144 passed
cd ../frontend && pnpm test && pnpm type-check && pnpm build   # 31 passed; build 437ms
node reports/v3/browser_smoke_cdp.mjs               # 30 PASS
# 备份恢复：backup -> delete scoring tables -> restore -> restart -> overview 68.99
# 敏感扫描：backend/.venv/bin/python reports/phase-08/scripts/sensitive_scan.py ...
# live AI：POST /api/v1/ai/insights/generate {"kind":"weekly_summary"} -> 502 (audit 12)
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| backend pytest | **144 passed**，1 warning in 4.70s | `reports/v3/evidence/backend_pytest.txt` |
| frontend Vitest | **31 passed**（9 files） | `reports/v3/evidence/frontend_test.txt` |
| type-check / build | 通过 / 通过（437ms；ECharts chunk warning） | `reports/v3/evidence/frontend_*.txt` |
| V3 browser smoke | **30 PASS / 0 FAIL**；0 exceptions/console errors | `reports/v3/evidence/browser_smoke.txt` |
| V3 独立评分 | 16/16 factor、4/4 dim、overall 一致；0 mismatch | `phase-02/replay_independent_results.json` |
| 步数去重 | 260,144 records；117,453 overlap min；raw→dedup -40.86%；逐日 0 mismatch；55,217 待判定 | `phase-03/step_dedup_audit_results.json` |
| 年度复算 | 12 行；workout 50→11→4；2024/2026 不完整年份已标 | `phase-03/annual_trends_audit_results.json` |
| API E2E（V3） | overview/dimension/factor/current-status/highlights/longevity/coverage/devices；invalid 422/404 | `test_v3_api.py`、smoke |
| 备份恢复 | backup 9.50s；删除 scoring 后 restore 21.01s；counts 1/4/26/1 + 12 insights；integrity ok；重启后 68.99 | `reports/v3/evidence/backup_restore_test.txt` |
| 敏感扫描 | 492 tracked / 417 artifacts / 94 logs + history/DB/API；**0 findings** | `reports/v3/evidence/sensitive_scan.json` |
| 真实 AI | V3 weekly 502 ai_invalid_output audit 12；按失败记录、不采用；V2 live success 旧审计保留 | `phase-07/ai_privacy_validation.md`、`ai_weekly_live.txt` |
| 视觉/响应式 | 1440/390 无 overflow；四瓣花/详情/下钻/卡片墙/年度表；暗色/reduced-motion/键盘 | `reports/v3/screenshots/`、smoke |

## 5. Gate 逐项检查（G8）
- [x] 真实数据端到端链路可运行：现有真实 DB→daily/baseline→V3 评分→API→四瓣花/详情/趋势/AI/档案；backup/restart 验证。
- [x] 评分与独立抽样计算一致：16/16 因子、4 维度、overall 独立复算一致（Phase 2）。
- [x] 步数去重结果有证据：分钟来源优先级；raw vs dedup；逐日与 daily 一致；待判定未删除（Phase 3）。
- [x] 首页 10 秒测试通过：首屏 headline/评分/评级/4 petals/3 changes/数据日期；smoke 1.6s 读到；截图。
- [x] 四维详情与长期趋势正确：4 维页、因子分/覆盖/解释；5 窗口；24 卡/6 组；年度/不完整年。
- [x] AI 输出可追溯且符合边界：只读 `get_v3_scoring` + E1/E2；prompt v2；无算分；无敏感字段；**V3 live weekly 失败未采用**（已知问题 V3-KI-09）。
- [x] API Key 和敏感数据未泄露：492/417/94 扫描 + history/DB/API 0 findings；`.env` ignored/未 tracked。
- [x] 备份恢复经过实际测试：删除全部 scoring 表后恢复；counts/integrity；重启正常。
- [x] 桌面与手机核心页面可用：30 PASS；四瓣花/详情/卡片墙/档案；暗色/reduced-motion。
- [x] 所有测试提供真实命令和结果：文件 `evidence/*`，不伪造。
- [x] 已知问题完整列出：V3-KI-04/08/09/10/11 与 V2 旧项在 `docs/known-issues.md`/`phase-08/known_issues.md`。
- [x] README 能指导另一位开发者启动和验证：README + deployment V3 命令；本轮真实 build/test 命令结果。

**G8：通过（自审核）。**

## 6. 数据核验
- 数据范围：`data/phi.db` 最新 `daily_metrics`/V3 run = **2026-12-16**；健康数据 period 2023-05-29..2026-12-16（各指标不同）。
- 有效样本/天数：24 指标、14,896 daily、96 baseline、120 legacy trend、1 V3 run/4 dims/26 factors/1 rule version；12 insights（3 success + 9 failed）。
- 抽样方法：Phase 2 独立评分脚本；Phase 3 全量 step 审计/年度复算；Phase 4-7 真实浏览器 1440/390 smoke；backup/restore + restart；sensitive scan。
- 与独立计算的差异：Phase2 factor 16/16、dimensions 4/4、overall 68.99 一致；V2.1 旧步数/RHR 差异已解释以 DB 为准；无未解释评分差。

## 7. 未解决问题
- V3-KI-09：V3 weekly_summary live 502 `ai_invalid_output`（audit 12），未采用；V3 AI live 成功未验证；V2 old success 仍为 V2证据。非阻塞、需后续重试/精简证据。
- V3-KI-04：sleep_inbed 截止 2026-08-29、sleep_total 可能含日间睡眠、sleep_structure display-only；睡眠相关置信度限制。
- V3-KI-08：步数同组多记录 55,217 分钟待判定；未删除、规则保留；后续细分审计。
- V3-KI-10：MetricDetailView 1.125MB chunk；devices 2.47s；manual browser smoke/no CI；无鉴权/loopback（延续）。
- V3-KI-11：主观打卡仅禁用占位；metric_trend 未加 V3 factor E3；压力仅生理/行为辅助。
- 其他 V2 旧问题（provider 1305 偶发、大包导入慢、空库 UX、ECharts）保留但不阻塞；AI live V3失败为本轮新增。

## 8. 方向一致性
- 符合 V3.0 产品定位：是；先结论后证据、四维、个人基线、可解释、数据不足诚实。
- 保留 V2.0 数据链路：是；导入/daily/baseline/旧 API 未删；V3 additive tables/APIs。
- 是否破坏未来 HealthKit 接入能力：否；数据源/字段/只读工程边界保留。
- 是否存在虚构数据：否；真实 DB/独立复算/真实浏览器通过；AI 失败未采用。
- 是否存在未经证实的健康结论：否；评分限定/caveat、压力辅助声明、非诊断；AI 不做因果/诊断；未验证 AI 不展示。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**本轮 V3.0 MVP 迭代完成；先等待用户审核/验收。** 不开始 V3.1/V3.5。
- 前置条件：用户确认 G8；V3.1 优先 V3-KI-09 AI live、V3-KI-08 步数同组审计、V3-KI-04 睡眠口径、V3-KI-10 性能/ECharts/鉴权/E2E CI。
