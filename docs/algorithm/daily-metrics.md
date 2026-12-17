# 每日指标口径（Phase 4，`daily-v1`）

- 实现：`backend/app/analytics/daily_metrics.py`
- 指标注册表：`backend/app/analytics/metrics.py`
- 重建命令：`cd backend && .venv/bin/python -m app.analytics.cli rebuild`
- 产物：`daily_metrics`（每个 metric × local_date 一行）
- 不读取/不修改原始文件；只读取标准化后的 `health_samples`、`workouts`、`activity_summaries`。
- **缺失日期不写行、不补 0、不插值**；没有观测记录的日期在 series 查询中表现为 `points` 缺失，coverage 会降低。
- 若某天源数据真实为 0（例如 ActivitySummary 的 exerciseTime=0 / standHours=0），该 0 是观测值，不是缺失值。

## 1. 指标清单（24 个）

核心 12 个：心率、静息心率、HRV (SDNN)、睡眠总时长、步数、活动能量、锻炼时间、运动次数、运动时长、运动距离、VO₂ Max、血氧。
另有 12 个辅助指标：核心/深睡/REM/清醒/卧床、站立小时、呼吸频率、步行速度、环境音量、耳机音量、睡眠腕温、睡眠呼吸紊乱。
完整清单见 `GET /api/v1/metrics`，字段为 `key / label / unit / value_field / aggregation / description / minimum_valid_days`。

| key | 标签 | 单位 | 日值字段 | 核心 |
|---|---|---|---|---|
| `heart_rate` | 心率 | count/min | `value_mean` | 是 |
| `resting_heart_rate` | 静息心率 | count/min | `value_mean` | 是 |
| `hrv_sdnn` | HRV (SDNN) | ms | `value_mean` | 是 |
| `sleep_total` | 睡眠总时长 | min | `value_sum` | 是 |
| `steps` | 步数 | count | `value_sum` | 是 |
| `active_energy` | 活动能量 | kcal | `value_sum` | 是 |
| `exercise_time` | 锻炼时间 | min | `value_sum` | 是 |
| `workout_count` | 运动次数 | count | `value_sum` | 是 |
| `workout_duration` | 运动时长 | min | `value_sum` | 是 |
| `workout_distance` | 运动距离 | km | `value_sum` | 是 |
| `vo2max` | 最大摄氧量 (VO₂ Max) | mL/min·kg | `value_mean` | 是 |
| `oxygen_saturation` | 血氧 | % | `value_mean` | 是 |
| `sleep_core` | 核心睡眠 | min | `value_sum` | 否 |
| `sleep_deep` | 深睡 | min | `value_sum` | 否 |
| `sleep_rem` | REM 睡眠 | min | `value_sum` | 否 |
| `sleep_awake` | 睡眠中清醒 | min | `value_sum` | 否 |
| `sleep_inbed` | 卧床时间 | min | `value_sum` | 否 |
| `stand_hours` | 站立小时 | h | `value_sum` | 否 |
| `respiratory_rate` | 呼吸频率 | count/min | `value_mean` | 否 |
| `walking_speed` | 步行速度 | km/h | `value_mean` | 否 |
| `environmental_audio` | 环境音量 | dBASPL | `value_mean` | 否 |
| `headphone_audio` | 耳机音量 | dBASPL | `value_mean` | 否 |
| `wrist_temperature` | 睡眠腕温 | °C | `value_mean` | 否 |
| `sleeping_breathing_disturbances` | 睡眠呼吸紊乱 | count | `value_mean` | 否 |

## 2. 来源分组与优先级

- 每个指标每日只使用一个“来源组”，避免把不同采样频率直接按样本数加权。
- 来源组：
  - **Watch 组**：source 包含 `iWatch`/`Watch`，或 device name 为 `Apple Watch`；Series 5 与 Series 11 合并，不拆分。
  - **iPhone 组**：source/device 包含 `iPhone`。
  - **其他**：华为运动健康、Keep、血氧等未归入前两组的来源。
- 点采样指标按 `source_preference` 选择当天第一个有值的组：
  - 默认：Watch > iPhone > 其他。
  - `walking_speed`、`headphone_audio`：iPhone > Watch > 其他（实际数据中 iPhone 为主）。
  - `oxygen_saturation`：Watch > 其他 > iPhone。
- 选组只影响当天该指标的取值；原始表的全部来源/设备仍保留。
- 对点采样指标，组内每个样本参与日统计（样本数=当日所选来源组的样本数）；不把另一来源组的样本数作为权重。
- S5/S11 的同日样本合在同组（在设备切换期间最多是两段连续阶段；不会拆成两个指标）。

## 3. 点采样指标

对 `heart_rate`、`resting_heart_rate`、`hrv_sdnn`、`respiratory_rate`、`oxygen_saturation`、VO₂ Max、腕温、呼吸紊乱、环境/耳机音量、步行速度：

- 记录 `value_mean`、`value_median`、`value_min`、`value_max`；`value_sum` 为空。
- `sample_count` = 当天所选来源组的原始样本数。
- 只使用数值字段非空、有限值的样本。
- 血氧源值为 0–1 场景，先选组再 ×100 写入 `%`。
- HRV 只使用 `HKQuantityTypeIdentifierHeartRateVariabilitySDNN`；不把其他 HRV 指标混在同一 metric。
- 静息心率、VO₂ Max、血氧等稀疏值不会因为某天样本少而推断为其他天；没有记录即无 daily 行。

## 4. 区间型和总量型指标

### 4.1 睡眠

- 来源：`HKCategoryTypeIdentifierSleepAnalysis`。
- **夜晚归属**：使用 `end_time_utc + original_tz_offset_minutes` 的 local end date（醒来日期），而不是 startDate 的 local_date。跨午夜的睡眠属于第二天/醒来日。
- 只统计有效期 >0 的段。
- `sleep_total` = AsleepCore + AsleepDeep + AsleepREM + AsleepUnspecified 的分钟和；不含 Awake、InBed。
- 每个 nights/metric 独立按 Watch > iPhone > 其他选择一个“有相关类别”的来源组：
  - `sleep_total` 选择有 asleep 段的组；若当晚只有 iPhone InBed，则不会产生 `sleep_total=0`。
  - `sleep_inbed` 选有 InBed 的组（Watch 优先，其次 iPhone/其他）。
  - `sleep_core/deep/rem/awake` 同理选择有该类别的组。
- `sample_count` = 用于该指标的相关段数。
- 睡眠分钟由源 start/end（UTC）计算后保留 3 位小数写入。

### 4.2 步数合并规则（Phase 4 确定）

规则：**每个 StepCount 样本 value 按持续时间等比例摊到覆盖的每个 1 分钟桶；每个分钟桶选来源优先级最高的组（Watch > iPhone > 其他），只累加该组；最后按分钟所属 local date 汇总。**

- 不是把多来源原始步数直接相加。
- 不是 simple day-max（那样会丢掉来源间的部分日覆盖）。
- 依据：实际数据候选规则对比（`reports/phase-04/step_rule_evaluation.txt`）：
  - raw 直接相加：13,873,713；
  - day max：7,983,236；
  - Watch-first：7,420,954；
  - minute-start 粗略优先级：12,138,399（存在重叠/起点效应多算）；
  - **区间摊分分钟优先级：8,205,601（1,057 天）← 采用**。
- `sample_count` = 至少有一个被选分钟片段来自该条原始记录的 distinct 原始 StepCount 记录数。
- 分钟归属使用样本的 `original_tz_offset_minutes` 转为本地时间；跨越午夜的分钟段按本地日期归属。

### 4.3 ActivitySummary 优先，原始 fallback

- 有 `activity_summaries` 的日期：
  - `active_energy` ← `active_energy_kcal`
  - `exercise_time` ← `exercise_time_min`
  - `stand_hours` ← `stand_hours`
  - `sample_count=1`（summary 记录）。
- 没有可用 summary 的日期：
  - `active_energy` / `exercise_time` 从原始记录按来源组优先级求和（Watch > iPhone > 其他），`sample_count` 为所用原始记录数；
  - 同一天不会 summary + 原始重复相加。
- `stand_hours` Phase 4 只用 ActivitySummary，不用 `AppleStandHour` 原始记录 fallback（后续可扩展）。
- `exercise_time=0` / `stand_hours=0` 是 summary 的真实值，保留为 0。

### 4.4 运动（Workout）

- Workout 按 `start_time_utc` 转 Asia/Shanghai 的本地日期归属。
- 每日有 workout 才写：
  - `workout_count` = 当日 workout 数；
  - `workout_duration` = duration 非空者求和，sample_count=非空 duration 数；
  - `workout_distance` = distance 非空者求和，sample_count=非空 distance 数。
- 当日没有 workout 记录时，不写 0；也不把「没有记录」推断为「确定没有运动」。Phase 5 使用时需结合覆盖说明。

## 5. 统计字段

- `value_mean` / `value_median` / `value_min` / `value_max`：点采样指标使用。
- `value_sum`：睡眠/步数/能量/锻炼/站立/运动次数/运动时长/运动距离等总量指标使用。
- `sample_count`：当日所选原始样本/摘要/段数（口径见各节）。
- `unit`：固定标准单位。
- `algorithm_version="daily-v1"`；每次 rebuild 替换全部 daily_metrics 行，事务失败则回滚。
- `computed_at`：本次重建时间（UTC），不用于统计。

## 6. 有效性、缺失和阈值

- 没有观测日不写 daily 行，不补 0，不插值。
- **合理性范围**（仅用于基线/明显错值过滤，不是医学诊断）：
  - heart_rate 20–250 bpm；resting 20–200；HRV 1–500 ms；睡眠 0–1440 min；步数 0–200000；active energy 0–5000 kcal；exercise 0–1440 min；VO₂Max 5–90；SpO₂ 50–100%；呼吸 4–60；腕温 30–43°C；呼吸紊乱 0–100；音频 0–140 dBASPL；速度 0–10 km/h。
- 有效天数/覆盖率按 series window 计算：`calendar_days = end-start+1`，`valid_days = daily 行数`，`coverage_ratio = valid_days/calendar_days`。
- 最低有效天：
  - `7d`: 4；`30d`: 15；`90d`: 45；`365d`: 180；`all`: 30。
  - 稀疏指标（VO₂Max、SpO₂、腕温、睡眠呼吸紊乱）额外下限 20，实际取 max(窗口阈值, 20)。
- 这些阈值用于 `sufficient`/基线 `center_value`；不足时返回 `insufficient_data` 语义，不给出过度确定的中心值。
- 数据质量与偏差：本阶段不做临床判断，也不做 AI。

## 7. 查询

- CLI 重建：`cd backend && .venv/bin/python -m app.analytics.cli rebuild`（daily_metrics + health_baselines 同事务）。
- API：
  - `GET /api/v1/metrics`：注册表 + 可用日期范围/有效天数/样本量；
  - `GET /api/v1/metrics/{metric}/series?window=7|30|90|365|all&end_date=YYYY-MM-DD`
  - `GET /api/v1/metrics/{metric}/baselines`
- 示例：`curl 'http://127.0.0.1:8000/api/v1/metrics/heart_rate/series?window=30'`。
- API 仅 Phase 4 数据查询，不含 Phase 5 的 trend label/assessment。
