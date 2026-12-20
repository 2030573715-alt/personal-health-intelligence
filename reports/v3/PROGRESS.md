# V3.0 升级工作进度

- 开始：2026-12-20（Asia/Shanghai）
- 基线：V2.0 / Phase 8 完成，commit `1550231`
- 用户授权：每个 P 阶段自检 G 通过后可直接进入下一阶段；非阻塞问题无需请示；每 Phase 更新本进度文件与 `docs/known-issues.md`；仅真正阻塞时交付这两个文件后停止。
- 当前阶段：**V3.0 Phase 0–8 全部完成（G0–G8 自审核通过）；V3.2 首页改版完成，等待用户审核/验收**

## 阶段状态

| Phase | 状态 | Gate | 报告 | 说明 |
|---|---|---|---|---|
| 0 现有 V2.0 仓库与数据审计 | ✅ 完成 | G0 通过 | [phase-00/self_review.md](phase-00/self_review.md) | 仓库/数据/API-UI 审计与增量迁移计划；未改业务代码/原始数据 |
| 1 评分规则配置与数据口径冻结 | ✅ 完成 | G1 通过 | [phase-01/self_review.md](phase-01/self_review.md) | 四维权重 40/30/20/10；26 因子配置 + 评分规范 + 数据字典；4 配置测试通过；不编造临床锚点 |
| 2 评分引擎 + 真实数据回放 | ✅ 完成 | G2 通过 | [phase-02/self_review.md](phase-02/self_review.md) | 四维评分 68.99/一般；16 有效因子；独立重算 16/16 factor、4 维、overall 一致；143 tests passed；迁移 351c8772c130 |
| 3 数据口径修正与步数去重 | ✅ 完成 | G3 通过 | [phase-03/self_review.md](phase-03/self_review.md) | 260,144 步数审计；重叠 117,453 分钟；raw 13,873,713→8,205,600.72；同组待判定 55,217 分钟；年度复算与 V2.1 差异已披露；rebuild digest 不变 |
| 4 首页当前状态与四瓣花 | ✅ 完成 | G4 通过 | [phase-04/self_review.md](phase-04/self_review.md) | CurrentStatusView + HealthFlower SVG + 3 条真实重点变化 + 玻璃/暗色/reduced-motion；browser smoke 30 PASS |
| 5 四维详情与指标下钻 | ✅ 完成 | G5 通过 | [phase-05/self_review.md](phase-05/self_review.md) | 四维详情/因子卡、5 窗口下钻、基线带、设备 transition、stress 免责声明 |
| 6 长期趋势卡片墙 | ✅ 完成 | G6 通过 | [phase-06/self_review.md](phase-06/self_review.md) | 6 组 24 卡、5 窗口、sparkline、年度复算 12 行、不完整年度/设备标注 |
| 7 AI 洞察与健康档案适配 | ✅ 完成 | G7 通过 | [phase-07/self_review.md](phase-07/self_review.md) | get_v3_scoring 只读工具 + prompt v2；V3RecordSummary；真实 weekly live 502 ai_invalid_output audit 12（已披露） |
| 8 全链路回归、性能与交付 | ✅ 完成 | G8 通过 | [phase-08/self_review.md](phase-08/self_review.md) | 144 backend + 31 frontend tests；V3 browser smoke 30 PASS；score/backup/restore 实测；docs/README 更新 |
| V3.2 首页改版（圆环 + 信息精简） | ✅ 完成 | 自审核通过 | [v3.2/self_review.md](v3.2/self_review.md) | 三层首页（结论句 / 四维评分圆环 / 2–3 条变化）；ScoreDonut + RollingFigure + donutGeometry；删除 HealthFlower；144 backend + 40 frontend tests；smoke 53 PASS；评分规则与后端数据未变 |

## 最近核验

- Phase 0 只读审计：131 backend tests / 29 frontend tests 基线；DB 1,950,277 samples / 14,896 daily / 96 baseline / 120 legacy assessments；原始导出未修改。
- 最近通过 Gate：G8（Phase 8）；其后 V3.2 首页改版自审核通过。V3.2 核验：backend 144 passed、frontend 40 passed、type-check/build 通过、smoke 53 PASS / 0 FAIL / 0 exception / 0 console error；API 仍返回 68.99（一般）/ 65.42 / 81.26 / 62.53 / 59.39，评估日 2026-12-16。
- 下次更新：用户审核后。

## 阻塞判断

当前无阻塞。已识别数据差异/稀疏项列为非阻塞已知问题（`docs/known-issues.md` V3 section），通过规则降级、数据不足状态和 Phase 3 复算处理。
