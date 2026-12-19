# V3.0 Phase 08 — 全链路回归报告

- 日期：2026-12-20；数据库 `data/phi.db`；当前数据日 2026-12-16；版本 `3.0.0 / factor-rules-3.0.0`。
- 范围：现有真实 DB/当前导入批次 → 标准化日指标 → 基线 → V3 因子/维度/总分 → V3 API → 四瓣花首页/四维详情/指标下钻/Longevity/AI/健康档案 → 备份恢复。

## 1. 全链路运行

| 阶段 | 实测 | 证据 |
|---|---|---|
| 数据/导入 | 当前 DB 1,950,277 samples、42 types、9 sources、65 workouts、857 summaries、55 assets、2 import batches；原 XML 未改 | Phase 0 数据审计；Phase 3 审计 |
| 日指标/基线 | 14,896 daily / 96 baselines，Phase 3 real rebuild 6.84s，digest 与 rebuild 前相同 | `phase-03/rebuild_comparison.txt` |
| V3 评分 | `python -m app.analytics.cli rebuild` 内自动 `rebuild_scoring`；overall **68.99/一般**；四维 65.42/81.26/62.53/59.39；16 有效因子；run id 1 | `phase-02/scoring_replay_report.md`；`api/v1/v3/assessments/overview` |
| V3 独立核验 | 16/16 因子、4/4 维、overall 一致；mismatches=[] | `phase-02/replay_independent_results.json` |
| V3 API | overview/dimension/factor/current-status/highlights/longevity all/coverage/devices 全部 200；无 snapshot 404；invalid 422 | `backend/tests/test_v3_api.py`；browser smoke |
| 浏览器 | 30 PASS / 0 FAIL；1440/390；四瓣花→详情、四维详情、下钻窗口、稀疏 vo2max 隐藏、Longevity 24 卡 + 5 窗口、AI/档案；console errors 0、exceptions 0 | `evidence/browser_smoke.txt`；`reports/v3/screenshots/` |
| AI | mock 全流程通过；真实 live weekly 一次 → 502 ai_invalid_output（audit 12，未采用）；AI disabled/缺失/超时测试通过；非 AI 不受影响 | `phase-07/ai_privacy_validation.md`、`evidence/ai_weekly_live.txt`、backend pytest |
| 健康档案 | V3RecordSummary 显示 24 覆盖、8 稀疏/不足、34 来源汇总、Watch5→Watch7 过渡、v3 版本、AI 隐私；旧导入/批次保留 | browser smoke/profile screenshot；`V3RecordSummary` |
| 备份/恢复 | 先 backup 然后删除全部 scoring 表 → 恢复 → 计数回到 1 run /4 dim /26 factors /1 rule version /12 insights；integrity ok；重启后 overview 68.99/4 维 | `evidence/backup_restore_test.txt`；backup 9.50s/restore 21.01s |
| 测试 | backend **144 passed**，frontend **31 passed**，type-check/build 通过 | `evidence/*.txt` |

## 2. Gate G8 对照

| G8 项 | 结果 | 证据 |
|---|---|---|
| 真实数据端到端链路可运行 | ✅ | 上述全链路 |
| 评分与独立抽样计算一致 | ✅ | Phase2 16 因子/4 维/overall 独立复算；0 mismatch |
| 步数去重结果有证据 | ✅ | 260,144 records、117,453 overlap minutes、-40.86%、逐日 0 mismatch、55,217 待判定标记 |
| 首页 10 秒测试通过 | ✅ | 首屏含总分/评级、4 花瓣、3 条变化、数据日期；smoke 1.6s 已读到；`dashboard-*.png` |
| 四维详情与长期趋势正确 | ✅ | smoke 4 dims、factor cards、5 窗口、24 卡/6 组、annual table；API/独立核验 |
| AI 输出可追溯且符合边界 | ✅（有 live 失败已知） | `get_v3_scoring` mock & evidence; live weekly 502 未采用；无诊断词；Key 不泄露；旧 V2 成功审计仍有据 |
| API Key 和敏感数据未泄露 | ✅ | `evidence/sensitive_scan.txt` 0 findings（history/DB/API/logs/tracked/artifacts） |
| 备份恢复经过实际测试 | ✅ | delete scoring/restored counts 完整；integrity ok；重启后 API 正常 |
| 桌面与手机核心页面可用 | ✅ | 30 PASS，1440/390 无 overflow；暗色/reduced-motion/键盘 |
| 所有测试提供真实命令和结果 | ✅ | `evidence/*`、各 phase self_review；无编造 |
| 已知问题完整列出 | ✅ | `docs/known-issues.md` + `phase-08/known_issues.md` |
| README 能指导另一开发者启动/验证 | ✅ | README V3 section + `docs/deployment.md` 命令；本轮 build/preview/test 实测 |

**G8：通过（自审核）。V3.0 MVP 迭代完成，等待用户审核。**
