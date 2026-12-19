# PHI V3.0 评分规范（`3.0.0` / `factor-rules-3.0.0`）

- 配置：`backend/app/analytics/scoring/rules_v3_0.json`
- 状态：**V3.0.0 初始配置**；生效日期 2026-12-20。
- 范围：v3 评分只使用 `daily_metrics`（以及由原始睡眠段派生的“作息规律性”），不由 AI 或前端计算。
- 重要：评分用于个人长期观察与信息组织，**不是临床量表、医学诊断、疾病预测或心理测量**。

## 1. 四维与权重

| key | 显示名 | 总权重 |
|---|---|---:|
| recovery | 基础生命体征与恢复 | 40% |
| exercise | 运动与体能 | 30% |
| behavior | 日常行为与生活环境 | 20% |
| stress | 心理与压力状态 | 10% |

权重合计 100%。`stress` 是辅助推断维度，页面/API 始终保留“非直接测量、不能判定焦虑/抑郁”说明。

## 2. 评分层级与五档

1. 因子分 0–10（中文评级按同一分数区间换算）。
2. 维度分 = `10 × Σ(有效因子分×权重) / Σ(有效因子权重)`，0–100；无有效因子 → `null`、`insufficient_data`，不按 0 分。
3. 总分 = 有效维度分按原权重加权后除以有效权重（归一），要求：**至少 2 个维度有效且有效维度权重和 ≥ 0.60**；否则总分为 `null`，状态 `insufficient_data`。总分旁显示有效维度数。

五档（按未四舍五入分数判断；边界连续无空档；界面显示一位小数）：

| 分数（因子 0–10 / 维度 0–100） | 评级 |
|---|---|
| [0,3) / [0,30) | 明显异常 |
| [3,5) / [30,50) | 不太理想 |
| [5,7) / [50,70) | 一般 |
| [7,9) / [70,90) | 比较健康 |
| [9,10] / [90,100] | 状态很好 |

“明显异常”是系统内部档位，不是医学异常诊断。

## 3. 当前窗口与个人基线

- 当前窗口：最新 `daily_metrics.local_date` 往前 30 天（含端点），因子值为有效日值的**中位数**。
- 个人基线：当前窗口**之前**的 90 天；若有效天不足（< 因子最低有效天数）回退到之前 180 天并标注实际窗口；仍不足则不评分。
- 点/总量指标使用 `daily_metrics` 的 `value_mean` / `value_sum`（由指标注册表决定）。
- 基线稳健尺度：`scale = max(IQR/1.349, MAD×1.4826, min_scale)`（`min_scale` 见配置；MAD 以中位数为中心）。
- 覆盖：`valid_days`、`expected_days`、`ratio=valid_days/expected_days`；**缺失不补 0**。因子覆盖率=有效参与权重/该维度全部已配置初始权重；数据覆盖率=有效参与因子 coverage_ratio 按有效权重加权平均。两者分开返回。
- 窗口基线不等于 V2 的 `health_baselines` 快照（后者以最新日为终点）；V3 从日值独立计算，不复用旧 `health_assessments` 的结论。

## 4. 锚点与方向

| 方式 | 公式 / 锚点 | 使用例子 |
|---|---|---|
| clinical_anchor | 两端之间线性插值并 clamp 0..10；`score=10×(v-zero)/(full-zero)` | 睡眠总时长 zero=270min(4.5h), full=450min(7.5h) |
| personal_baseline higher | `full=center+full_z×scale`, `zero=center+zero_z×scale`；线性 | full_z=1.0, zero_z=−1.5 |
| personal_baseline lower | `full=center−full_z×scale`, `zero=center+zero_z×scale`（zero_z 正数，在上侧） | RHR/听力暴露/作息偏离 |
| personal_baseline two_sided | `|z|≤full_band_z` →10；`|z|≥zero_band_z`→0；中间线性 | 呼吸频率/腕温：full_band_z=0.5, zero_band_z=2.0 |
| inferred_composite | 复用指定源因子的分数平均值；要求所需源因子有效 | 压力三维辅助因子 |
| display_only | 无分数（不会进入维度分母） | 血氧、睡眠阶段结构、整体心率、VO₂ Max 等 |

- 临床锚点仅 V3.0 明确给出的**产品参考锚点**（睡眠总时长；血氧仅保留候选锚点、默认不启用），不是对所有个体的临床标准；不得自行添加其他临床阈值。
- 方向不意味着“所有指标越高越好”；`resting_heart_rate` 低方向、暴露类低方向、呼吸/腕温双侧、睡眠 toward_target 均分别配置。
- 显示项（display_only）永远不产生分数、不以 0 分进入平均；条件项在质量核验不足时同样只展示。

## 5. 因子最低数据要求（V3.0.0 实际启用）

- 个人基线因子：当前窗口有效天数 ≥21（部分需正锻炼日/有效周数），且基线窗口有效天 ≥21。
- 睡眠总时长：≥21 有效夜；血氧候选需 ≥30 有效日但 V3.0.0 不启用；VO₂Max ≥20 仅展示。
- exercise_time：≥12 个正锻炼分钟日；workout_count：≥8 个有效周，近期无记录时显示数据不足，不补 0；风险/其它见字典。
- 有效因子不足/为 null 的因子不进入分母；维度的 `valid_factor_count` 与 `missing_factor_count` 均返回。
- `stress` 维度要求至少 2 个独立组合信号有效（当前三个组合因子），主观打卡默认关闭、不进入分母。

## 6. 版本化与更新

- `algorithm_version=3.0.0`, `rule_version=factor-rules-3.0.0`；规则同时写入 `scoring_rule_versions`（config JSON + path + effective_from + change_summary）。
- 修改锚点/权重/最低样本必须升 `rule_version`，在变更记录写明；V2 旧 `trend-v1` 不受影响。
- 重算：`python -m app.analytics.cli score`（仅 V3 评分）或 `rebuild`（daily+baseline+V2 legacy+V3 score）；只替换当前版本的 run，旧版本 run 可保留。
- 缓存键：数据最新日期 + 当前/基线窗口 + algorithm_version + rule_version；新导入后需 rebuild 才更新快照（API 的 `evaluation_date` 必须来自 run，不伪装最新数据时间）。

## 7. 变更记录

| 日期 | rule_version | 变更 |
|---|---|---|
| 2026-12-20 | factor-rules-3.0.0 | V3.0.0 初始配置：四维 40/30/20/10；恢复 5 个评分因子+3 展示；运动 5 个评分+3 展示；行为 4 个评分+2 展示；压力 3 个辅助组合+1 默认关闭的主观项 |

## 8. 已知限制（不隐藏）

- `sleep_total` 沿用 V2 daily-v1（按醒来日汇总全部 Asleep 段），现有数据中有少部分夜晚包含午后睡眠段；V3.0.0 使用 30 天中位数并标注 [`V3-KI-04`](../../docs/known-issues.md)。`sleep_inbed` 只到 2026-08-29。
- `workout_count` 最近 90 天无记录，V3.0.0 将运动频率因子视为数据不足、不用 0 分；VO₂Max 稀疏，仅展示。
- 无主观打卡（默认关闭）；压力维度的三个组合因子复用恢复/运动/行为信号，不是独立生理测量。
- 睡眠规律性采用自实现“主睡眠簇”规则（见数据字典），其阈值 3 小时是最长主要睡眠簇的业务规则，不是临床标准。
