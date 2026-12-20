# V3.0 因子数据字典

- 配置：`backend/app/analytics/scoring/rules_v3_0.json`；算法/规则版本 `3.0.0` / `factor-rules-3.0.0`。
- 当前窗口 30 天；基线窗口 90 天，不足回退 180 天；当前值统计=有效日值中位数。
- “展示” = display_only，不计分、不进分母。权重合计分别是 recovery 16 / exercise 14 / behavior 9 / stress 10（为初始计划权重含展示项）。

## 1. 因子清单

| 维度 | factor key | 权重 | 单位 | 评分方式/方向 | 最低数据 | 状态/v3.0.0 |
|---|---|---:|---|---|---|---|
| recovery | sleep_total 睡眠总时长 | 3 | min | clinical_anchor / toward_target (4.5h=0,7.5h=10) | ≥21 夜 | 评分 |
| recovery | hrv_sdnn HRV(SDNN) | 3 | ms | personal_baseline / higher | ≥21 日 | 评分 |
| recovery | resting_heart_rate 静息心率 | 3 | count/min | personal_baseline / lower | ≥21 日 | 评分 |
| recovery | respiratory_rate 呼吸频率 | 2 | count/min | personal_baseline / two_sided (z±0.5→10, z±2→0) | ≥21 日 | 评分 |
| recovery | sleep_structure 睡眠阶段结构 | 2 | min | display_only | ≥21 夜 | 展示 |
| recovery | oxygen_saturation 血氧 | 1 | % | display_only（候选锚点 90–98 未启用） | ≥30 日 | 展示 |
| recovery | wrist_temperature 睡眠腕温 | 1 | °C | personal_baseline / two_sided | ≥21 夜 | 评分（S11 起 2026-08-30） |
| recovery | heart_rate 整体心率 | 1 | count/min | display_only | ≥21 日 | 展示 |
| exercise | steps 去重步数 | 3 | count | personal_baseline / higher | ≥21 日 | 评分 |
| exercise | exercise_time 锻炼时长 | 3 | min | personal_baseline / higher | ≥21日且≥12正锻炼分钟日 | 评分 |
| exercise | workout_count 运动频率 | 2 | 次/日 | personal_baseline / higher（≥8 周有效数据） | 最近90天无 workout 记录时不足 | 因不足不参与 |
| exercise | active_energy 活动能量 | 2 | kcal | personal_baseline / higher | ≥21 日 | 评分 |
| exercise | heart_rate_intensity 心率区间/强度 | 2 | count/min | display_only（区间口径未验） | ≥12 运动日 | 展示 |
| exercise | walking_speed 步行速度 | 1 | km/h | personal_baseline / higher | ≥21 日 | 评分 |
| exercise | floors_climbed 爬楼层数 | 1 | count | display_only（日汇总未冻结） | ≥21 日 | 展示候选 |
| exercise | vo2max 最大摄氧量 | 0 | mL/min·kg | display_only | — | 只展示 |
| behavior | sleep_regularity 作息规律性 | 3 | min | personal_baseline / lower | ≥21 夜 | 评分（派生） |
| behavior | stand_hours 站立行为 | 2 | h | personal_baseline / higher | ≥21 日 | 评分 |
| behavior | environmental_audio 环境噪声暴露 | 1 | dBASPL | personal_baseline / lower | ≥21 日 | 评分（日均值） |
| behavior | headphone_audio 耳机声音暴露 | 1 | dBASPL | personal_baseline / lower | ≥21 日 | 评分（日均值） |
| behavior | daylight 日照时间 | 1 | min | display_only | ≥21 日 | 展示候选 |
| behavior | basal_energy 基础能量消耗 | 1 | kcal | display_only | ≥30 日 | 展示候选 |
| stress | stress_autonomic HRV+静息心率组合 | 3 | 分 | inferred_composite，源 hrv_sdnn + resting_heart_rate | 两者均有效 | 辅助推断 |
| stress | stress_sleep 睡眠恢复信号 | 3 | 分 | inferred_composite，源 sleep_total + sleep_regularity | 两者均有效 | 辅助推断 |
| stress | stress_activity 活动变化信号 | 2 | 分 | inferred_composite，源 steps + active_energy | 两者均有效 | 辅助推断 |
| stress | subjective_stress 主观压力/情绪打卡 | 2 | 0–10 | display_only / 默认关闭 | ≥7 条有效记录才可启用 | 未启用（无数据） |

## 2. 指标口径（关键）

- **sleep_total**：V2 daily-v1；按醒来日归属；AsleepCore/Deep/REM/Unspecified 之和，不含 Awake/InBed。当前值 30 天中位数（min）。
- **hrv_sdnn**：仅 `HKQuantityTypeIdentifierHeartRateVariabilitySDNN`；不是其他 HRV 类型。
- **resting_heart_rate** / **respiratory_rate** / **wrist_temperature**：daily 指标的日值中位数（点指标 `value_mean` 再取窗口中位）。
- **steps**：去重后日值（分钟来源优先级）；用 `value_sum`；没有补 0。
- **exercise_time**：daily 的 `exercise_time`（Apple Exercise Time 优先、无摘要回退原始）；“有效运动日” = 值 >0 的日子，至少 12 日。
- **active_energy**：ActivitySummary 的 active energy；与 workout energy 不重复相加。
- **stand_hours**：ActivitySummary 的 `standHours`（小时），不是 `AppleStandHour` 原始分钟，也不是 `AppleStandTime`。
- **walking_speed**：iPhone 优先；个人基线。
- **environmental_audio / headphone_audio**：日均 dBASPL；是平均暴露水平，不能从记录条数推断；低暴露方向，仅个人基线观察，**不作听力诊断**。
- **wrist_temperature**：数据仅从 2026-08-30 的 S11 阶段起；只在该阶段内比较，旧期无值，不补 0。设备切换/可比性在 API `health-record/devices` 返回。
- **sleep_regularity（派生）**：`HealthSample` 睡眠分析 Asleep* 段，按醒来日聚合；按来源选 Watch 优先（无则 iPhone/其他）；按本地时间排序，将相邻段开始与上一段结束的间隔 ≤180 分钟连成一个簇，取总睡眠时间最长的簇作为主要睡眠；`onset`=簇最早开始，`wake`=簇最晚结束，均换算成“18:00 起算的分钟”；若当晚无主要睡眠、或不足 3h，不产生该夜值。
  - 基线 90 天（不足≥21 夜时回退 180 天）：先算基线 `onset`/`wake` 的中位；对每晚 `dev_i=(|onset_i−基线onset中位|+|wake_i−基线wake中位|)/2`；基线 center=median(dev_i)，scale=max(IQR(dev)/1.349, MAD(dev)*1.4826, 10)。
  - 当前每个有效夜同样的 dev_i（相对基线中位）；当前值=median(dev_i)（分钟）；方向 lower 越好；full=center−1×scale, zero=center+1.5×scale。
  - 这是产品业务规则（不是临床标准）；不是“睡眠质量”测量，仅表示作息时间相对个人常态的波动。

## 3. 缺失、条件与排除（`exclusion_reason`）

`insufficient_current_data`（当前有效天不足）、`insufficient_baseline_data`（基线不足/回退后仍不足）、`display_only`（配置仅展示）、`positive_days_below_minimum`、`valid_weeks_below_minimum`、`source_factor_unavailable`（压力组合所需源因子缺）、`subjective_disabled`（主观打卡关闭）。所有因子都保留 `valid_days` / `coverage` / `status`；无分不伪造为 0。

## 4. 评分解释字段（API 返回）

每个 factor 至少返回：`factor_key`, `factor_name`, `dimension_key`, `weight`, `unit`, `score`（可空）, `rating`（可空）, `current_value`（可空）, `baseline`（center/scale/valid_days/window_start/end/fallback） , `anchors`（方法/数值端点）, `comparison`（delta/delta_percent/direction）, `coverage`（valid_days/expected_days/ratio）, `included_in_dimension`, `exclusion_reason`, `explanation_code`, `explanation`, `method`, `direction`, `algorithm_version`, `rule_version`, `sources`/`value_source`（如适用）。

## 5. 已知数据限制（V3.0.0）

- 血氧、VO₂Max、腕温、睡眠呼吸紊乱为稀疏，后两者按规则仅展示/需条件；`sleep_inbed` 至 2026-08-29。
- 最近 90 天没有 workout 记录（最后 2026-04-15），`workout_count` 因子数据不足，不能把缺失当 0 次。
- 当前窗口/基线窗口来自最新 `daily_metrics`（2026-12-16）。2024 年数据不是完整自然年，年度对比要标注。
- 数据不足/部分维度缺失：首页圆环中该维度为灰色虚线扇区，环心与标签不显示假分；总分只在 ≥2 个维度有效且有效权重和 ≥0.60 时显示，否则 null。
