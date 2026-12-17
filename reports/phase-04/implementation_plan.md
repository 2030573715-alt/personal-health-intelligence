# Phase 4 实施计划：每日汇总与个人基线

- 依据：`docs/V2.0《个人健康系统初步构建》.md` Phase 4（第 600 行起）
- 起始提交：`31e528f`（Phase 3）
- 计划日期：2026-12-17
- 范围：仅 Phase 4；不实现 Phase 5 趋势标签/评估结论，不调用 AI，不新增前端分析页。

## 1. 输入与约束

- 数据源：Phase 3 已导入的 `data/phi.db`。
  - `health_samples` 1,950,277 条、`workouts` 65 条、`activity_summaries` 857 条。
- 只读原始标准化表；Phase 4 的汇总结果全部可重算。
- 缺失天不补 0；没有样本的日期不写 daily_metrics 行。
- 单位使用固定标准：bpm 沿用 `count/min`，HRV `ms`，睡眠 `min`，步数 `count`，能量 `kcal`，运动 `min`/`km`，血氧 `%`，VO2Max `mL/min·kg`。
- 不把 S5/S11 拆成两套指标；统一为一个 watch 来源组，保留 source/device 于原始表。

## 2. 日汇总口径（草案，实现时以文档/测试为准）

### 2.1 点采样指标

- 心率、静息心率、HRV-SDNN、呼吸频率、血氧、VO2Max、睡眠腕温、睡眠呼吸紊乱、环境音量、耳机音量、步行速度：
  - 先按 `local_date` 分组；
  - 按来源优先级选组：Apple Watch 组（S5+S11 合并）优先，iPhone 组/其他组依指标 fallback；
  - 同组内计算 daily mean/median/min/max 与 sample_count；
  - `value_field=value_mean`。
- 心率/静息心率不把 Huawei 的最高频来源与 Watch 混在一起；有 Watch 的日期只用 Watch。若当天无 Watch，才 fallback。
- 血氧原始值为 0–1 小数，Phase 4 转为 `%`（×100）；HRV 只处理 `HKQuantityTypeIdentifierHeartRateVariabilitySDNN`，不混用其他 HRV 定义。
- 耳机音量以 iPhone 组优先（实际数据 iPhone 为主）；步行速度以 iPhone 组优先。

### 2.2 区间/总量指标

- 睡眠：按 **醒来/local end date** 归属夜晚；不从 startDate 的 local_date 直接分组。
  - 睡眠总时长 = AsleepCore + AsleepDeep + AsleepREM + AsleepUnspecified 的分钟和。
  - 另存 `sleep_core`、`sleep_deep`、`sleep_rem`、`sleep_awake`、`sleep_inbed`。
  - 来源优先级 Watch > iPhone > 其他；按每个指标选择有该指标的来源组（避免把 iPhone 的 InBed 当 asleep）。
  - 只有 asleep 记录才写 `sleep_total`；只有 InBed 记录的夜晚不生成卧床以外总时长，不补 0。
- 步数：采用 **“区间按时长摊分 + 每分钟来源优先级”** 合并规则：
  - 每个 StepCount 样本把 value 按持续时间等比例摊到跨过的每个 1 分钟桶；
  - 每个分钟桶选优先级最高的来源组（Watch > iPhone > 其他），只计该组；
  - 汇总到 daily total，记录贡献原始样本数；
  - 依据见 `reports/phase-04/step_rule_evaluation.txt`：原始直接相加 13,873,713；day-max 7,983,236；watch-first 7,420,954；minute-start 粗略规则 12,138,399（重叠/起点规则会多算）；区间摊分规则 8,205,601。采用最后一种，因为它既合并多来源部分日覆盖，又避免重叠时段双计。
- 活动能量/锻炼时间/站立小时：
  - 有 `ActivitySummary` 的日期优先使用 `active_energy_kcal` / `exercise_time_min` / `stand_hours`（sample_count=1）；
  - 没有 summary 的日期，活动能量和锻炼时间从原始记录按来源组分fallback求和；站立小时暂仅使用 summary；
  - 不把 summary 和原始记录同一天再相加。
- 运动：从 `workouts` 按本地开始日期（Asia/Shanghai）汇总 `workout_count`、`workout_duration_min`、`workout_distance_km`；有记录才写。
- `value_sum` 用于总量指标；点采样指标用 `value_mean` 为主；日汇总的最小/中位/最大只在适用指标写入。
- 所有 daily_metrics 行带：
  - `unit`
  - `sample_count`（当日所用原始样本/片段数；summary 日 = 1）
  - `algorithm_version="daily-v1"`
  - `computed_at`

### 2.3 待实现指标（第一版）

核心：
`heart_rate`, `resting_heart_rate`, `hrv_sdnn`, `sleep_total`, `steps`, `active_energy`, `exercise_time`, `workout_count`, `workout_duration`, `workout_distance`, `vo2max`, `oxygen_saturation`

辅助：
`sleep_core`, `sleep_deep`, `sleep_rem`, `sleep_awake`, `sleep_inbed`, `stand_hours`, `respiratory_rate`, `walking_speed`, `environmental_audio`, `headphone_audio`, `wrist_temperature`, `sleeping_breathing_disturbances`

## 3. 基线与采样要求

- 基线窗口：`30d`、`90d`、`365d`、`all`（最后日期为 metric 最新日或指定 end_date）。
- 基线算法 `baseline-median-iqr-v1`：
  - 每日值 -> 中位数 `center_value`；
  - P25 / P75 -> `dispersion_low` / `dispersion_high`；
  - 记录 `sample_count`、`valid_day_count`、`window_start`、`window_end`、`window_days`、`unit`。
- 明示阈值（有效天）：
  - `7d` 查询 / 最低 4 天；`30d` 最低 15；`90d` 最低 45；`365d` 最低 180；`all` 最低 30。
  - VO2Max、血氧、腕温、睡眠呼吸紊乱等稀疏指标另设最低有效天 20，取窗口阈值与 20 的较大值。
- 明示合理性范围（不作为医学诊断）：心率 20–250 bpm、RHR 20–200、HRV 1–500 ms、睡眠 0–24h、步数 0–200000、活动能量 0–5000 kcal、锻炼 0–1440min、VO2Max 5–90、血氧 50–100%、呼吸 4–60、腕温 30–43°C、呼吸紊乱 0–100、音频 0–140 dBASPL、步行速度 0–10 km/h。
- 基线计算排除：值为 null、sample_count=0、超出合理性范围的每日值；被排除的数量记录在自审核/质量报告中。
- 有效天数不足时不写可用于判断的中心值：baseline 仍可保留行并记录样本数，但 `center_value/dispersion` 为空（API 返回 sufficient=false）。
- 基线使用每日值等权（每日一个指标值），不复用高频样本数放大权重；sample_count 只作覆盖记录。
- `algorithm_version` 字段用于版本管理；重建每日指标时替换当前 daily version（daily-v1），重建基线仅替换当前基线 version。

## 4. 查询与接口

- 查询服务：
  - 7/30/90/365/all 的 metric series；
  - 返回 calendar_days、valid_days、coverage_ratio、sample_count、sufficient、min_valid_days；
  - missing days 不补值（返回 points 中缺日；coverage 说明缺日）。
- API（Phase 4 仅数据查询，不做 Phase 5 趋势/评估标签）：
  - `GET /api/v1/metrics`：指标定义、日期范围、有效天数、样本量；
  - `GET /api/v1/metrics/{metric}/series?window=7|30|90|365|all&end_date=...`；
  - `GET /api/v1/metrics/{metric}/baselines`：30/90/365/all 基线（含 sufficient）。
- CLI：`python -m app.analytics.cli rebuild`，事务内重建 daily_metrics + health_baselines。
- 不实现：`/metrics/{metric}/trend`、评估摘要、AI、健康分数。

## 5. 自动化测试

- 日汇总：
  - 点采样均值/中位/最小/最大、sample_count；来源优先级（Watch 不被高频 Huawei 拖偏）。
  - 睡眠跨夜归属、阶段和总时长、InBed/Awake 排除、来源 fallback、不补零。
  - 步数区间摊分/分钟优先级；冲突来源双计不得出现；样本计数。
  - ActivitySummary 优先 + 原始 fallback；Workout 按本地日期汇总；血氧 % 转换。
  - 缺失日期无 daily 行；重算幂等。
- 基线：
  - median/IQR 精确值；有效性范围过滤；有效天数阈值；稀疏指标 insufficient；sample_count 记录；算法版本。
  - 窗口 30/90/365/all；数据不足不产生中心值。
- 查询/API：
  - 7/30/90/365/all；coverage 和缺日；无数据/无效 metric 错误；summary/fallback 结果。
  - `GET /metrics`、`/series`、`/baselines` 的最小契约。
- 回归：Phase 1/2/3 现有 49 条测试必须继续通过。
- 实际数据执行：CLI rebuild 后核对各指标日数、覆盖、baseline 与样本量；输出报告。

## 6. 预计交付

- `app/analytics/{metrics,daily_metrics,baselines,queries,cli}.py`
- `app/api/v1/metrics.py`、`app/schemas/metrics.py`
- `tests/test_daily_metrics.py`、`tests/test_baselines.py`、`tests/test_metrics_api.py`
- `docs/algorithm/daily-metrics.md`、`docs/algorithm/baselines.md`、`docs/decisions/0004-phase-4-metrics.md`
- `reports/phase-04/{implementation_plan.md,self_review.md,quality_report.md,step_rule_evaluation.txt,...}`
- 实际 `data/phi.db` 新建 daily_metrics/health_baselines 行（本地、Git 忽略）
- 完成后停下等待 G4 审核；不进入 Phase 5。
