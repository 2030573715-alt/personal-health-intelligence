# V3.0 升级工作进度

- 开始：2026-12-20（Asia/Shanghai）
- 基线：V2.0 / Phase 8 完成，commit `1550231`
- 用户授权：每个 P 阶段自检 G 通过后可直接进入下一阶段；非阻塞问题无需请示；每 Phase 更新本进度文件与 `docs/known-issues.md`；仅真正阻塞时交付这两个文件后停止。
- 当前阶段：**Phase 3 完成（G3 通过）→ 进入 Phase 4**

## 阶段状态

| Phase | 状态 | Gate | 报告 | 说明 |
|---|---|---|---|---|
| 0 现有 V2.0 仓库与数据审计 | ✅ 完成 | G0 通过 | [phase-00/self_review.md](phase-00/self_review.md) | 仓库/数据/API-UI 审计与增量迁移计划；未改业务代码/原始数据 |
| 1 评分规则配置与数据口径冻结 | ✅ 完成 | G1 通过 | [phase-01/self_review.md](phase-01/self_review.md) | 四维权重 40/30/20/10；26 因子配置 + 评分规范 + 数据字典；4 配置测试通过；不编造临床锚点 |
| 2 评分引擎 + 真实数据回放 | ✅ 完成 | G2 通过 | [phase-02/self_review.md](phase-02/self_review.md) | 四维评分 68.99/一般；16 有效因子；独立重算 16/16 factor、4 维、overall 一致；143 tests passed；迁移 351c8772c130 |
| 3 数据口径修正与步数去重 | ✅ 完成 | G3 通过 | [phase-03/self_review.md](phase-03/self_review.md) | 260,144 步数审计；重叠 117,453 分钟；raw 13,873,713→8,205,600.72；同组待判定 55,217 分钟；年度复算与 V2.1 差异已披露；rebuild digest 不变 |
| 4 首页当前状态与四瓣花 | ⏳ 下一步 | — | — | 新首页/总状态 API、四瓣花、重点变化 |
| 5 四维详情与指标下钻 | 待开始 | — | — | 因子卡、下钻、设备标记、心理说明 |
| 6 长期趋势卡片墙 | 待开始 | — | — | 分类、窗口、迷你图、跨年验证 |
| 7 AI 洞察与健康档案适配 | 待开始 | — | — | evidence builder 四维、AI 页面/档案 |
| 8 全链路回归、性能与交付 | 待开始 | — | — | E2E、独立核验、备份恢复、文档、最终自审核 |

## 最近核验

- Phase 0 只读审计：131 backend tests / 29 frontend tests 基线；DB 1,950,277 samples / 14,896 daily / 96 baseline / 120 legacy assessments；原始导出未修改。
- 最近通过 Gate：G3（Phase 3）。步数去重审计/年度复算/rebuild digest 不变。
- 下次更新：Phase 4 自审核后。

## 阻塞判断

当前无阻塞。已识别数据差异/稀疏项列为非阻塞已知问题（`docs/known-issues.md` V3 section），通过规则降级、数据不足状态和 Phase 3 复算处理。
