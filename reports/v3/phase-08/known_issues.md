# V3.0 Phase 08 — 最终已知问题清单

> 完整可维护版本：[docs/known-issues.md](../../../docs/known-issues.md)（V3 section + V2 历史）。本文件是最终交付摘要；所有问题均真实披露，不阻塞 G8。

## 已关闭（本 V3 迭代解决）
- **V3-KI-01**：V3 四维评分配置/引擎/快照表/API 已实现；回放 & 独立核验通过（P2）。
- **V3-KI-02**：V2.1 参考数字与 DB 差异已用真实复算解释；以 DB 为准，未照抄；年度/步数报告留档（P3）。
- **V3-KI-03**：旧 V2 五维→V3 四维导航/页面/API 切换完成；旧 `/assessments/*` 仅 legacy 回归（P4–6）。
- **V3-KI-05**：稀疏/无数据因子已按展示/数据不足处理（workout_count 不 0 分；VO2max 只展示；血氧不启用）；UI 有覆盖/原因（P2/P6）。
- **V3-KI-06**：AI 只读工具接入 V3 评分；weekly evidence E1=四维、E2=趋势；prompt v2；mock/隐私边界通过（P7）。
- **V3-KI-07**：步数审计/去重规则验证、年度复算、rebuild 一致性完成；规则保留（P3）。

## 开放（均非 G8 阻塞；按用户授权已披露并继续）

| ID | 问题 | 影响 | 建议 |
|---|---|---|---|
| V3-KI-04 | `sleep_inbed` 止于 2026-08-29；sleep_total 按醒来日全部 Asleep 可能含日间睡眠；sleep_structure 仅展示 | 睡眠/压力因子的置信度限制 | 核对原始睡眠分段、冻结口径；改动升版本；当前 UI caveat |
| V3-KI-08 | 同组多记录同分钟 55,217 分钟为待判定，未删除；目前按同组相加 | 可能有少量同组重复 | 后续用元数据/sync ID 细审；改规则需升 daily-v1 版本 |
| **V3-KI-09** | **V3 weekly_summary 真实 live 502 `ai_invalid_output`（audit id 12；weekly-summary-v2；未采用）**；V3 health_qa 未 live；旧 V2 success id5/6/11 仍是 V2 证据 | 无法宣称 V3 AI 线上生成已验证；AI 功能仍可降级、非 AI 全正常 | 检查模型输出/精简证据（prompt_tokens 4810）后重试 weekly → health_qa；成功且 validation passed 才关闭 |
| V3-KI-10 | MetricDetailView chunk 1,125.19 kB（ECharts 整包）；devices 端点 group by 约 2.47s；浏览器 smoke 手动 CDP；无鉴权仅 loopback | 性能/工程债务；公网不可用（延续 V2 限制） | V3.1：ECharts 按需、设备摘要缓存、Playwright/CI、鉴权 |
| V3-KI-11 | 压力主观打卡仅默认关闭占位（无记录接口）；metric_trend 尚未加入 V3 factor E3；压力因子复用恢复/行为信号 | 压力维度只基于生理/行为辅助推断，不包含主观 | V3.1 用户确认后实现；扩展 metric trend 证据 |

## V2 保留项（见 docs/known-issues.md 下半部）
- P6-KI-02 措辞残留/03 prompt 版本 → 本次已把版本升 v2（03; part of V3-KI-06），措辞过滤仍待；P6-KI-05 provider 1305 偶发；P8-KI-02 大包重复导入慢；P8-KI-03 网页上传同步；P8-KI-04 空库 UX；P8-KI-06 无鉴权/ECharts chunk。均不作为 V3.0 阻塞。
