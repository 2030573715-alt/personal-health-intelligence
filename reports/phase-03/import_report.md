# Phase 3 实际导入与数据质量报告

- 日期：2026-12-17
- 数据源：`/Users/a1-6/Downloads/apple_health_export/`（只读）
- 导入命令：`.venv/bin/python -m app.importers.cli import /Users/a1-6/Downloads/apple_health_export`
- 导入器：`app/importers/`（lxml iterparse + 分块事务）
- 数据库：`data/phi.db`（本地，Git 忽略；约 1.2 GB）
- 结果：**正式导入完成；重复导入验证完成；未进入 Phase 4**

## 1. 导入批次

| 批次 | 状态 | records_seen | records_inserted | records_skipped_duplicate | records_skipped_nested | records_failed | workouts_inserted | activity_summaries_inserted |
|---|---|---|---|---|---|---|---|---|
| 1 | completed | 1,950,277 | 1,950,277 | 0 | 3 | 0 | 65 | 857 |
| 2 | completed | 1,950,277 | 0 | 1,950,277 | 3 | 0 | 0 | 0 |

- 第 1 批：首次导入，插入 **1,950,277** 条 `health_samples`，65 条 Workout，857 条 ActivitySummary，55 条 source_assets；耗时 **457.75 秒**。
- 第 2 批：同一目录重复导入，插入 **0**，跳过重复 **1,950,277**；65 条 Workout、857 条 ActivitySummary、55 条 source_assets 均跳过重复；耗时 **351.12 秒**。
- 顶层 Record 1,950,277；嵌套 Record 3（不写入）；records_failed 0；records_unsupported 0。
- 导入前的空数据库备份：`data/backups/phi-phase3-preimport-20261217-100428.db`（Git 忽略）。

## 2. 记录类型分布（42 类）

| sample_type | 数量 |
|---|---|
| HKQuantityTypeIdentifierPhysicalEffort | 446,248 |
| HKQuantityTypeIdentifierHeartRate | 300,582 |
| HKQuantityTypeIdentifierStepCount | 260,144 |
| HKQuantityTypeIdentifierActiveEnergyBurned | 214,840 |
| HKQuantityTypeIdentifierBasalEnergyBurned | 210,078 |
| HKQuantityTypeIdentifierDistanceWalkingRunning | 148,718 |
| HKQuantityTypeIdentifierWalkingSpeed | 43,376 |
| HKQuantityTypeIdentifierWalkingStepLength | 43,365 |
| HKQuantityTypeIdentifierRespiratoryRate | 39,194 |
| HKQuantityTypeIdentifierWalkingDoubleSupportPercentage | 39,090 |
| HKQuantityTypeIdentifierAppleStandTime | 37,307 |
| HKQuantityTypeIdentifierEnvironmentalAudioExposure | 28,980 |
| HKQuantityTypeIdentifierHeadphoneAudioExposure | 27,440 |
| HKCategoryTypeIdentifierSleepAnalysis | 22,791 |
| HKQuantityTypeIdentifierAppleExerciseTime | 20,109 |
| HKQuantityTypeIdentifierWalkingAsymmetryPercentage | 19,258 |
| HKCategoryTypeIdentifierAppleStandHour | 17,246 |
| HKQuantityTypeIdentifierFlightsClimbed | 8,979 |
| HKQuantityTypeIdentifierHeartRateVariabilitySDNN | 4,256 |
| HKQuantityTypeIdentifierStairDescentSpeed | 3,971 |
| HKQuantityTypeIdentifierRunningSpeed | 3,731 |
| HKQuantityTypeIdentifierStairAscentSpeed | 3,028 |
| HKQuantityTypeIdentifierOxygenSaturation | 2,395 |
| HKQuantityTypeIdentifierTimeInDaylight | 1,779 |
| HKQuantityTypeIdentifierRestingHeartRate | 967 |
| HKQuantityTypeIdentifierWalkingHeartRateAverage | 794 |
| HKQuantityTypeIdentifierDistanceCycling | 417 |
| HKQuantityTypeIdentifierEnvironmentalSoundReduction | 415 |
| HKCategoryTypeIdentifierAudioExposureEvent | 224 |
| HKQuantityTypeIdentifierAppleWalkingSteadiness | 172 |
| HKQuantityTypeIdentifierSixMinuteWalkTestDistance | 115 |
| HKQuantityTypeIdentifierAppleSleepingWristTemperature | 107 |
| HKQuantityTypeIdentifierVO2Max | 78 |
| HKQuantityTypeIdentifierAppleSleepingBreathingDisturbances | 39 |
| HKQuantityTypeIdentifierHeartRateRecoveryOneMinute | 31 |
| HKCategoryTypeIdentifierHeadphoneAudioExposureEvent | 3 |
| HKQuantityTypeIdentifierWorkoutEffortScore | 3 |
| HKQuantityTypeIdentifierBodyMass | 2 |
| HKQuantityTypeIdentifierHeight | 2 |
| HKCategoryTypeIdentifierHighHeartRateEvent | 1 |
| HKDataTypeSleepDurationGoal | 1 |
| HKQuantityTypeIdentifierNumberOfTimesFallen | 1 |

- 总计 1,950,277；`count(distinct source_hash)` = 1,950,277；缺失 value 0；时间顺序违规 0。
- 睡眠 22,791 条；HRV SDNN 4,256 条；心率 300,582 条。
- HRV 逐跳：4,256 条 HRV 记录含 beat 列表，共 234,051 个 `InstantaneousBeatsPerMinute`，**未落库**，只在导入 summary 计数。
- metadata：1,689,515 个 `MetadataEntry` 解析并写入 `metadata_json`（另有 `_source_creation_date`）；`source_record_id` 有值的记录 689 条（sync identifier）。
- 设备硬件完整保留 `Watch5,2`、`Watch7,18` 等带逗号的硬件标识。

## 3. 来源分布

| source_name | 数量 |
|---|---|
| yh的iWatch Series5 | 1,276,298 |
| yh的iPhone15pm | 342,926 |
| yh的iWatch Series11 | 217,745 |
| iPhoneX | 89,662 |
| 华为运动健康 | 23,574 |
| Keep | 50 |
| 血氧 | 16 |
| 健身 | 3 |
| 健康 | 3 |

9 个来源；Apple Watch Series 5 / Series 11 统一导入、保留 source/device；没有拆成两套指标。

## 4. source_assets 索引

| asset_type | 文件数 | record_count 合计 |
|---|---|---|
| cda_xml | 1 | — |
| ecg_csv | 11 | 169,455 |
| gpx | 42 | 42,689 |
| healthkit_xml | 1 | 1,950,277 |

- `healthkit_xml`：1 个主 XML，record_count = 顶层 Record 数 1,950,277。
- `cda_xml`：1 个 `export_cda.xml`，**未解析**（record_count 空）；只保留文件级索引。
- `ecg_csv`：11 个 ECG CSV，共 169,455 个数值采样行（轻量计数，不解析为样本）。
- `gpx`：42 个 GPX，共 42,689 个 `<trkpt>` 点（轻量计数，不解析为样本）。
- 55 个 source_assets 的 sha256 与 Phase 0 manifest **完全一致**（55/55）。
- 原始文件不复制进数据库/Git；`source_assets` 只存文件名、hash、大小、轻量 record_count 与相对路径。

## 5. 数据质量与回溯

| 检查 | 结果 |
|---|---|
| `health_samples` 行数 | 1,950,277（与 Phase 0 顶层 Record 一致） |
| 唯一 `source_hash` | 1,950,277 / 1,950,277 |
| 同时缺失 numeric/text 值 | 0 |
| 时间顺序违规 | 0 |
| 无效 Record / Workout / ActivitySummary | 0 / 0 / 0 |
| 嵌套 Record 跳过 | 3（WorkoutEffortScore） |
| 重复导入新增行 | 0（第二次导入全部跳过） |
| source_assets 与 Phase 0 manifest | 55/55 哈希一致 |
| 随机样本回溯 | 5/5 条与源 XML 全部字段一致（见下） |

随机抽样的 5 条样本（seed 20261217）：id 174411、691591、824623、1182801、1936035。逐字段（类型、起止 UTC、数值/文本、单位、本地日期、来源、硬件、软件、source_record_id、metadata_json）对比通过；`import_verification.txt` 显示 `VERIFY_OK`。

**source_hash 设计说明**：实际扫描确认，若 fingerprint 不包含 `creationDate`，会有 43 组同类型/同时间/同值/同来源的记录发生碰撞；这 43 组 creationDate 均不同。当前 fingerprint 包含 creationDate，因此 1,950,277 条全部保留且唯一。详见 `docs/import/apple-health.md`。

## 6. 当前仍未做（Phase 4+）

- `daily_metrics`、`health_baselines`、`health_assessments`、`health_insights` 仍为 0 行。
- 不计算每日步数合并、睡眠汇总、基线、趋势、异常评估。
- 不调用 GLM/AI。
- 不实现前端导入页面（Phase 7）。
- 不解析 ECG/GPX 波形/轨迹为健康样本；不解析 CDA observation。
