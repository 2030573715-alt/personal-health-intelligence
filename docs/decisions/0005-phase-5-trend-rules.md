# 0005 Phase 5 趋势与评估规则（trend-v1）

- 日期：2026-12-17
- 状态：已接受（Phase 5 基线）
- 相关：[趋势评估口径](../algorithm/trend-assessment.md)

## 决定

1. 评估窗口用 7/30/90/365 天；参考周期是与当前等长的前一周期；个人基线是当前周期开始前的全部历史（用 `compute_baseline(..., "all", end_date=...)` 重算）。
2. 不直接使用 Phase 4 尾部快照基线来比较当前周期，避免当前周期进入基线造成泄漏；估值仍与 Phase 4 使用同一算法。
3. 24 个指标均有方向规则；12 个核心指标全部有显式方向。HRV 为 higher_is_better 仅在个人基线内成立；超出基线统一 out_of_baseline，不直接解读为更健康。心率类为 lower_is_better；步数/能量/运动/VO₂Max 为 higher；睡眠和血氧用目标范围。
4. 稳健尺度 = max(IQR/1.349, 指标 min_scale)；deviation 为相对个人基线的 robust z；`out_of_baseline` 阈值为 |z| ≥ 2.5；方向变化阈值为 ±0.5。
5. `fluctuating` 需要平衡的双侧日数（high/low 各 ≥2，比例≥0.5）或斜率与净变化冲突；单日异常不能直接触发。标签优先级 `insufficient_data > out_of_baseline > fluctuating > improving/declining > stable`（数据不足先于所有标签）。
6. 五维映射覆盖全部 24 指标；维度标签按 worst-important 优先级，需保留全部成员标签与不足列表，不用算术平均或健康分。
7. 整体状态用 `stable` / `attention` / `insufficient_data`；生成 top changes 最多 3 条和数据质量计数，不产生 0–100 分数。
8. 评估行写入 `health_assessments`；每个 metric row 带 evidence（当前/参考/基线窗口、有效天、样本数、日值、统计量、阈值、规则版本、方向、目标范围）。当前版本重建只替换 `trend-v1`，保留其他版本。
9. API 增补 `/metrics/{metric}/trend`、`/assessments/overview`、`/assessments/{dimension}`；`/metrics` 增加 direction/target 字段。
10. 不实现 Phase 6 AI 洞察、不新建 health_insights、不做因果/相关性结论。

## 理由

- 使用相同长度的前一周期能让趋势变化可比；使用全部当前周期前历史能更好代表个人基线且避免当前周期泄漏。
- 稳健 z 与方向阈值能减轻采样密度、偏态和单日异常影响；单日异常测试与边界测试保障。
- 目标范围（睡眠 420–540 min、血氧 95–100%）只作趋势参照，不做医疗判断。
- 五维 worst-important 聚合避免稳定指标掩盖单项异常/数据缺失。

## 实际结果（2026-12-17）

- 120 assessment rows；96 metric / 20 dimension / 4 overall；rule version `trend-v1`。
- 四个窗口 overall 都是 attention：7d declining、30d fluctuating、90d declining、365d fluctuating。
- 96 metric 标签合计：improving 8、stable 39、declining 4、fluctuating 16、out_of_baseline 0、insufficient_data 29。
- 当前没有 |z|≥2.5 的指标；out_of_baseline 机制由单元测试覆盖。
