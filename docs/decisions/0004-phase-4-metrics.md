# 0004 Phase 4 每日指标与个人基线口径

- 日期：2026-12-17
- 状态：已接受（Phase 4 基线）
- 相关：[每日指标](../algorithm/daily-metrics.md)、[个人基线](../algorithm/baselines.md)

## 决定

1. 实现 24 个 daily_metrics 指标：12 个核心指标 + 12 个辅助指标；缺失日期不写 0。
2. 点采样指标按来源组每日选择一个：Watch（S5+S11 合并）> iPhone > 其他；步行速度和耳机音量 iPhone 优先，SpO2 Watch→其他→iPhone。
3. 睡眠按醒来日期（local end date）归属；`sleep_total` 只含 asleep 阶段，不含 Awake/InBed；睡眠来源按指标选择 fallback。
4. 步数采用“区间按时长摊分 + 每分钟来源优先级”合并；不直接相加多来源，也不采用会丢覆盖的 day-max。
5. ActivitySummary 为 `active_energy`/`exercise_time`/`stand_hours` 的首选；没有 summary 的日期仅对 active_energy/exercise_time 使用原始记录 fallback，同日不叠加。
6. Workout 指标按本地开始日期归属，只对有 workout 的日期写行。
7. 基线采用每日值中位数 + P25/P75；每日值等权，sample_count 只作覆盖记录。
8. 基线版本 `baseline-median-iqr-v1`；每日汇总版本 `daily-v1`。重建是事务性的；当前版本可重算。
9. 窗口最低有效天 7d=4、30d=15、90d=45、365d=180、all=30；VO2Max、SpO2、腕温、睡眠呼吸紊乱额外最低 20 天；不足时 `center_value` 为 null、`sufficient=false`。
10. Phase 4 只提供 `GET /metrics`、`/series`、`/baselines` 查询；不实现 Phase 5 的 trend label/assessment。
11. 本阶段没有数据库 schema 变更；沿用 Phase 2 的 `daily_metrics`/`health_baselines`。

## 理由

- 实际数据同时有 Apple Watch S5/S11、iPhone 和华为等多来源；直接按样本数汇总会被采样频率/设备切换左右。
- `step_rule_evaluation.txt` 显示多来源原始相加 13.87M、day max 7.98M、watch-first 7.42M、minute-start 粗略 12.14M、区间摊分分钟优先级 8.21M；最后一种同时解决重叠与部分日覆盖。
- 夜晚/醒来日期归属避免把跨午夜睡眠拆错日期；InBed/Awake 与 asleep 分开可避免把 0 段当总睡眠。
- 中位数/IQR 对单日异常和偏态更稳健；每日一个值而不是每个心跳一个值，避免不同采样密度改变个人基线。

## 未决定/留待后续

- Phase 5 的 current vs reference period、趋势标签、方向规则、置信度/insufficient_data 展示。
- 关联只描述统计相关、不宣称因果。
- Phase 6 AI/Phase 7 前端/HealthKit。
