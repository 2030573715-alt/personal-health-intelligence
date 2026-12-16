# Phase 0 数据包审计

- 审计时间：2026-12-16 23:10–23:20（Asia/Shanghai）
- 数据包：`/Users/a1-6/Downloads/apple_health_export/`
- 审计方式：只读检查；未复制、移动、修改或删除原始文件
- 结论：**数据包可被成功读取，结构与内容足够支撑 V2.0 MVP 的导入与核心指标分析**。需要特别处理的是：不是 ZIP 而是解压目录、1.95M 条记录、跨设备步数重叠、睡眠分期重叠、百分比刻度、CDA 冗余、无稳定源记录 ID。

---

## 1. 路径与文件清单

### 1.1 数据包发现

- 实际路径：`/Users/a1-6/Downloads/apple_health_export/`
- 形态：**解压后的目录**，不是 ZIP 文件。
- 在 `~/Downloads` 中未找到 Apple Health 的 ZIP 压缩包；只有一个目录。
- 目录可读，权限正常。
- 原始目录未被修改。`reports/phase-00/apple_health_export_manifest.csv` 记录了 55 个有效文件的 SHA-256；本次复核全部一致（[manifest_verification.txt](manifest_verification.txt)）。

### 1.2 文件统计

| 文件/目录 | 文件数 | 大小 | 说明 |
|---|---:|---:|---|
| `导出.xml` | 1 | 879,201,496 bytes（838.47 MiB） | HealthKit 主数据 XML |
| `export_cda.xml` | 1 | 389,629,756 bytes（371.58 MiB） | HL7 CDA 临床文档格式导出 |
| `electrocardiograms/` | 11 | 1,301,914 bytes（1.24 MiB） | ECG CSV，30 秒单导联 |
| `workout-routes/` | 42 | 9,608,625 bytes（9.16 MiB） | GPX 运动轨迹 |
| `.DS_Store` | 1 | 6,148 bytes | macOS 系统文件，无数据价值 |
| **合计（含 .DS_Store）** | **56** | **1,279,747,939 bytes（约 1.28 GB）** | |
| **有效文件（不含 .DS_Store）** | **55** | **1,279,741,791 bytes** | 与 manifest 一致 |

### 1.3 校验文件

- `reports/phase-00/apple_health_export_manifest.csv`：55 个有效文件，含相对路径、类别、大小、SHA-256。
- [manifest_verification.txt](manifest_verification.txt)：本次重新计算 SHA-256；`missing=[]`、`mismatches=[]`。
- [data_package_validation.txt](data_package_validation.txt)：主 XML 的流式校验结果。
- [validate_package.py](validate_package.py)：本次只读校验脚本。

---

## 2. 主 XML（`导出.xml`）

### 2.1 格式与元数据

| 项目 | 结果 |
|---|---|
| 文件类型 | XML 1.0，UTF-8，含 DTD；单行属性较长 |
| 根元素 | `<HealthData locale="zh_CN">` |
| DTD 声明 | `HealthKit Export Version: 17` |
| 导出时间 | `2026-12-16 21:59:36 +0800` |
| 个人特征 Me | 出生日期 `2006-05-04`，生理性别 `HKBiologicalSexMale`；血型、Fitzpatrick 皮肤类型未设置 |
| 顶层元素 | `Record`、`Workout`、`ActivitySummary`；无 `Correlation`、`ClinicalRecord`、`Audiogram`、`VisionPrescription` |

### 2.2 顶层元素计数

由 `validate_package.py` 通过流式 `iterparse` 统计：

| 元素 | 数量 |
|---|---:|
| `Record`（顶层） | **1,950,277** |
| `Workout`（顶层） | **65** |
| `ActivitySummary`（顶层） | **857** |
| `ExportDate` | 1 |
| `Me` | 1 |

注意：`Record` 元素总数为 **1,950,280**；比顶层多出的 **3 条** 是嵌套在 `Workout` 内的 `WorkoutEffortScore`，同时它们也以顶层记录形式出现。若遍历所有 `Record` 而不按父节点过滤，会重复计数 3 条。

### 2.3 记录类型

- 共 **42 种** Record 类型。
- 顶层记录数前 12 类（完整 42 类见 [data_package_validation.txt](data_package_validation.txt)）：

| 类型 | 数量 | 说明 |
|---|---:|---|
| `HKQuantityTypeIdentifierPhysicalEffort` | 446,248 | 身体活动强度，Apple 派生指标 |
| `HKQuantityTypeIdentifierHeartRate` | 300,582 | 心率 |
| `HKQuantityTypeIdentifierStepCount` | 260,144 | 步数（多设备重叠） |
| `HKQuantityTypeIdentifierActiveEnergyBurned` | 214,840 | 活动能量 |
| `HKQuantityTypeIdentifierBasalEnergyBurned` | 210,078 | 基础能量 |
| `HKQuantityTypeIdentifierDistanceWalkingRunning` | 148,718 | 步行/跑步距离 |
| `HKQuantityTypeIdentifierWalkingSpeed` | 43,376 | 步行速度 |
| `HKQuantityTypeIdentifierWalkingStepLength` | 43,365 | 步长 |
| `HKQuantityTypeIdentifierRespiratoryRate` | 39,194 | 呼吸频率 |
| `HKQuantityTypeIdentifierWalkingDoubleSupportPercentage` | 39,090 | 步行双脚支撑占比 |
| `HKQuantityTypeIdentifierAppleStandTime` | 37,307 | 站立时间 |
| `HKQuantityTypeIdentifierEnvironmentalAudioExposure` | 28,980 | 环境声音暴露 |

其他重要类型：`SleepAnalysis` 22,791；`AppleExerciseTime` 20,109；`HeartRateVariabilitySDNN` 4,256；`OxygenSaturation` 2,395；`VO2Max` 78；`BodyMass` 2；`Height` 2。

### 2.4 时间与完整性

| 校验项 | 结果 |
|---|---|
| 最早 startDate | `2023-05-29 15:55:39 +0800` |
| 最晚 startDate | `2026-12-16 19:50:56 +0800` |
| 顶层记录中缺 `type` | 0 |
| 顶层记录中缺 `value` | 0 |
| `startDate > endDate` | 0 |
| 无 `value` 的 Record | 0（分类型记录也有 value） |
| 存在未来时间记录 | 未发现（最晚记录早于导出时间） |
| 时间跨度 | 1,298 天（约 3.5 年） |
| 高密度多模态期 | 2024-08-29 至 2026-12-16（约 840 天 / 2.3 年） |

注意：最早的数据来自 iPhone X（2023-05-29），当时没有 Apple Watch 的多模态数据。`导出.xml` 中的 Watch 数据自 2024-08-29 开始；血氧（2026-08-29）、腕温（2026-08-30）、睡眠呼吸紊乱（2026-11-07）等新指标更晚。

### 2.5 来源与设备

共 9 个 `sourceName`：

| 来源 | 记录数 | 时间范围 | 备注 |
|---|---:|---|---|
| `yh的iWatch Series5` | 1,276,298 | 2024-08-29 ～ 2026-09-06 | 主力 Apple Watch |
| `yh的iPhone15pm` | 342,926 | 2024-06-28 ～ 2026-12-16 | iPhone 15 Pro Max |
| `yh的iWatch Series11` | 217,745 | 2026-08-11 ～ 2026-12-16 | 新 Apple Watch；与 Series 5 有约 4 周重叠 |
| `iPhoneX` | 89,662 | 2023-05-29 ～ 2025-05-04 | 早期 iPhone |
| `华为运动健康` | 23,574 | 2024-08-05 ～ 2024-08-31 | 仅约 1 个月 |
| `Keep` | 50 | 2024-11-28 ～ 2024-12-24 | 22 次运动（6 跑 + 16 走） |
| `血氧` | 16 | 2026-09-08 ～ 2026-09-27 | 8 条心率 + 8 条手动血氧 |
| `健康` | 3 | 2024-08-29 ～ 2025-09-18 | 身高/体重/睡眠目标 |
| `健身` | 3 | 2024-10-14 ～ 2024-11-21 | 运动用力评分 |

注意：

- `sourceName` 带有人名前缀“yh的”；导入时应保留该名称的来源追溯能力，但前端展示和 AI 请求应使用脱敏后的来源标签。
- `device` 属性包含 `HKDevice` 内存地址（如 `0x758f8bd7a0`）及 name/model/hardware/software；内存地址不应参与幂等指纹。
- Series 5 与 Series 11 是同一产品体系的历史设备，不能拆成两套指标体系；应统一分析，同时保留 source/device 字段追溯。

### 2.6 HRV 嵌套数据

- `HeartRateVariabilitySDNN` 记录 **4,256 条**。
- 每条记录包含 `HeartRateVariabilityMetadataList`，其中有 `InstantaneousBeatsPerMinute` 子元素。
- 合计 **234,051 个逐跳 BPM 采样**，约 55 跳/条。
- 这是高价值数据，但同时是导入解析和内存管理的重点：不能在加载完整 DOM 后再处理；需在 `Record` 结束时消费并释放子元素。

### 2.7 Workout 与 ActivitySummary

- `Workout` 65 条：跑步 48 次、步行 17 次；合计约 19.9 小时、175.1 km。
- `Workout` 内还有 `WorkoutStatistics`、`WorkoutEvent`、`WorkoutRoute`、`WorkoutZoneGroup` 等子元素；`Workout` 中也可能出现嵌套 `Record`。
- 65 次运动 = Apple Watch Series 5 43 次（42 跑 + 1 走）+ Keep 22 次（6 跑 + 16 走）。对 Keep 与 Watch 的运动做过近时间检查：**未发现 10 分钟内同类型重叠**（[workout_overlap_check.txt](workout_overlap_check.txt)），暂不视为重复。
- `ActivitySummary` 857 条，按日有 `activeEnergyBurned`、`appleExerciseTime`、`appleStandHours` 及目标值；可作为每日活动圆环汇总来源。
- 已知差异：在 857 个同时有 `ActivitySummary` 与原始 `ActiveEnergyBurned` 记录的天里，原始记录求和比 ActivitySummary 日汇总平均高约 **2.1%**。`ActivitySummary` 可作为官方日汇总优先来源，原始记录保留为明细。

---

## 3. CDA 文件（`export_cda.xml`）

| 项目 | 结果 |
|---|---|
| 大小 | 389,629,756 bytes（371.58 MiB） |
| 格式 | HL7 CDA / XML 1.0 / UTF-8 |
| `observation` 数量 | 342,175 |
| 覆盖类型 | 心率 300,582、呼吸频率 39,194、血氧 2,395、身高 2、体重 2 |
| 与主 XML 关系 | 5 类数量与主 XML 完全一致；没有新增临床数据 |
| 隐私字段 | `patient/name` 含姓名；`birthTime` 含出生日期 |

结论：**CDA 在 V2.0 MVP 中是冗余的**。它不是额外临床数据源，不能提供血压、检验、用药、诊断或就诊信息。导入时应识别并明确记录“已检测但跳过”的原因；如果为了格式兼容需要保留，应单独存放，不让它参与核心指标计算，也不要发送给 AI。

---

## 4. ECG 与 GPX 附属文件

### 4.1 ECG CSV（`electrocardiograms/`）

- 11 个 CSV，均为 30 秒、单导联 Lead I 的原始电压数据。
- 分类：9 条“窦性心律”、2 条“记录结果不佳”。
- 采样率：513.82 Hz 或 512 Hz。
- 设备：Watch5,2 或 Watch7,18。
- 文件头为中文，数据为 µV；部分文件带“症状”字段。
- 这些文件不在主 XML 的 Record 类型中；V2.0 MVP 的核心指标（心率、睡眠、活动、HRV、VO2max、血氧）不依赖 ECG。建议作为**附属资产**检测、计数和保留原始文件，MVP 不解析为健康样本。

### 4.2 GPX（`workout-routes/`）

- 42 个 GPX，42,689 个轨迹点，覆盖 2024-10-13 ～ 2026-04-12。
- 每个点含经纬度、海拔、时间、速度、航向、水平和垂直精度。
- 精确坐标可反推常住位置和日常活动规律；默认不进入核心指标库，不发送给 AI，不作为 V2.0 MVP 的分析输入。MVP 只做检测、计数和原文件保留。

---

## 5. 数据质量与解析风险

| 风险/问题 | 证据 | 对 V2.0 的影响 | 处理建议 |
|---|---|---|---|
| 不是 ZIP，而是目录 | `~/Downloads/apple_health_export/` 无 ZIP | `POST /imports/apple-health` 如果只支持 ZIP，无法直接导入当前数据包 | 同时支持“服务器本地目录导入（CLI/本地模式）”与“ZIP 上传”；两者共用同一解析管线 |
| 879 MB XML，1.95M 条记录 | `导出.xml` 大小；流式校验耗时 12.89 秒、最大 RSS 约 22 MiB | 不能加载完整 DOM；上传/导入需要进度和超时控制 | 使用 lxml `iterparse`，逐条释放子元素，分批事务写 SQLite |
| 顶层与嵌套 Record 重复 | 3 条 WorkoutEffortScore 同时在 Workout 内和顶层 | 若不过滤父节点会多算 3 条 | 只导入 `HealthData` 直接子 `Record`；嵌套 Record 计入“跳过/重复”统计 |
| 无显式 Record UUID | Record 只有 type/value/source/device/start/end/creationDate 等属性 | 不能直接使用源记录 ID 做幂等 | 用类型+起止时间+值+单位+sourceName+sourceVersion+规范化设备字段+metadata sync ID 生成稳定指纹；不把设备内存地址纳入指纹 |
| 设备字符串含内存地址 | `device` 中有 `0x...` | 直接哈希 device 原始字符串可能导致跨次导出幂等失败 | 拆分 name/model/hardware/software；设备内存地址不参与指纹 |
| 多设备步数重叠 | 837 天同时有 Watch 与 iPhone 步数；原始求和 13,873,713 步，按日取较大值约 7,983,236 步（约 7,550 步/天） | 不能把原始步数求和当真实步数，也不能简称“步数” | Phase 4 需确定并测试跨设备合并规则；同时保留 source breakdown；MVP 可先标记为“source_merged_estimate” |
| 睡眠分段重叠 | InBed、Asleep、Awake 时间上重叠；831 夜、平均 6.66 小时入睡 | 把全部睡眠记录相加会重复计算 | 只汇总 AsleepCore/REM/Deep/Unspecified 作为睡眠时长；InBed/Awake 单独统计；夜间归属规则需文档化 |
| 百分比指标是 0–1 小数 | 血氧、步行稳定性、步行不对称、双脚支撑等 | 直接当 0–100% 展示会差 100 倍 | 统一换算为 0–100%；保留原始值和 conversion 记录 |
| 多来源指标频率不同 | 心率来源 4 个、步数来源 5 个、运动来源 2 个 | 把所有样本简单平均会被高频来源主导 | 按来源先聚合，再按指标来源优先级/合并规则处理；保留 source/device 和每源样本数 |
| CDA 冗余 | 342,175 条 observation，5 类完全重复 | 导入会重复 342k 条并增加隐私面 | 默认跳过 CDA，导入报告中明确说明；不发送给 AI |
| HRV 逐跳数据量大 | 4,256 条记录、234,051 个 beats | 全量入 SQLite 会增加复杂度和存储 | MVP 只持久化 SDNN 值；逐跳子元素计数并记录为“未持久化”，原始 XML 保留；如后续需要再单独设计 |
| 旧数据与新指标不均衡 | 2023-2024 早期以 iPhone 活动数据为主；血氧/腕温/呼吸紊乱自 2026-08 起 | 年度趋势会被不完整年份/新指标误导 | 窗口必须输出有效天数/覆盖率；稀疏指标必须走 `insufficient_data`；不与早期数据强行比较 |
| 缺临床信息 | 无血压、化验、用药、就诊、过敏；体重仅 2 条 | 不能做临床诊断/疾病预测 | 产品定位为健康趋势，不作诊断；UI/API 明确数据不足 |
| 隐私标识 | 姓名、出生日期、性别、设备名、精确时间、GPS | 原始数据泄露可重识别；数据起点为 17 岁 | 默认本地处理；AI 只收聚合摘要；分享/导出前脱敏；不在日志保存原始记录 |
| ZIP 处理风险（未来上传） | 当前没有 ZIP，但产品要支持 ZIP/XML | Zip Slip、超大文件、压缩炸弹、符号链接 | Phase 3 使用安全解压/流式读取；限制路径、大小、文件数和压缩比 |
| 数据来源名称含人名 | `sourceName` 为“yh的…” | 展示/AI 可能泄露姓名 | 数据库保留原始来源；UI 中显示脱敏标签；AI 输入不含原始 sourceName |

### 5.1 关键格式化规则

1. **时间**：源字符串形如 `2024-08-13 17:27:20 +0800`；存储时转 UTC，同时保留源时区偏移/本地日期。每日汇总按 Asia/Shanghai 的本地日期。
2. **单位**：保留原始单位与标准单位；数值做可追溯转换。
3. **缺失**：缺失日不填 0；`daily_metrics` 只写有数据的日期，并另算覆盖率。
4. **来源**：每条样本保存 source_name、规范化 device 信息、import_batch_id；S5/S11 合并评估但保留来源。
5. **去重**：顶层 Record 才进入 `health_samples`；嵌套 Record 计入统计但不重复写入。当前数据中只发现 2 组心率重复键、10 组步数重复键（按时间+值/起止+值计）。
6. **AI**：只传后端计算的聚合指标与证据，不传原始 XML、GPS、ECG、逐跳 BPM、姓名/生日/设备唯一标识。

---

## 6. 与 V2.0 MVP 的匹配度

| V2.0 核心指标/能力 | 本数据包覆盖 | 判断 |
|---|---|---|
| 心率 | 300,582 条，847 天 | 充分 |
| 静息心率 | 967 条，813 天 | 充分 |
| HRV（SDNN） | 4,256 条，824 天；另含 234,051 个逐跳 BPM | 充分（MVP 只取 SDNN） |
| 睡眠总时长与分期 | 22,791 段，831 夜；6 类分期 | 充分，注意重叠规则 |
| 步数 | 260,144 条，1,057 天 | 覆盖充分，但需跨设备合并口径 |
| 活动能量 | 214,840 条 + 857 天 ActivitySummary | 充分；ActivitySummary 可作日汇总优先来源 |
| 运动时长/次数 | 65 次 Workout | 充分，但 2026-04 后运动记录很少 |
| VO₂ Max | 78 条，76 天 | 有值但稀疏，需要最低样本要求 |
| 血氧 | 2,395 条，110 天（2026-08 起） | 有值但时间短，不能做强趋势；3 次 <80% 需谨慎提示 |
| 7/30/90/365 天窗口 | 多模态高密度期 840 天 | 足以做 7/30/90/365，但需按指标覆盖率判断 |
| 五个健康维度 | 心脏、睡眠、运动、日常活动有数据；活力维度可综合 | 可做；活力维度必须避免虚构单独测量值 |
| AI 证据 | 可由后端计算聚合指标 | 可行；不需要把原始数据发出去 |

**数据不足/不能做的判断**：

- 不能做临床诊断、疾病概率预测、用药建议。
- 不能做血压、血糖、血脂、营养、过敏等评估（没有数据）。
- 不能做完整体型/体重趋势（只有 2 条）。
- 不能将血氧 110 天的数据与 2023 年数据直接做长期同比。
- 不能把 Apple Watch S5 与 S11 拆成两套指标；但需标注设备切换。

---

## 7. 建议的导入边界（Phase 3 输入）

### 7.1 默认纳入

- `导出.xml` 的顶层 `Record`（42 类全部保留，未支持类型标记为待支持）。
- `Workout`（65 条）及基本运动字段。
- `ActivitySummary`（857 条），用于每日活动圆环汇总。
- 导入批次元数据、错误/跳过统计、来源文件校验。

### 7.2 默认不进入 MVP 分析表

- `export_cda.xml`：冗余，明确记录跳过原因。
- `electrocardiograms/*.csv`：检测并计数，保留原文件，不解析为健康样本。
- `workout-routes/*.gpx`：检测并计数，保留原文件，不解析为健康样本，不发送给 AI。
- HRV 逐跳 BPM 子元素：计数记录，MVP 不持久化；原始 XML 保留。
- `.DS_Store`：忽略。

### 7.3 需要后续决定

1. **步数每日合并规则**：Watch 优先、日最大、按小时/分钟源优先，或其他；需要在 Phase 4 做对照验证并形成文档。
2. **活动能量/锻炼时间**：是否以 ActivitySummary 为日汇总主来源，Record 为回退来源（当前倾向：是）。
3. **HRV 逐跳数据**：V2.0 是否要单独建表保存，或只保留在原始 XML 中。
4. **ECG/GPX**：V2.0 是否需要在“健康档案”中展示文件清单/数量（不影响核心指标）。
5. **实际数据导入路径**：CLI 本地目录导入 vs 浏览器上传 ZIP；当前产品规格要求 ZIP/XML，但用户实际包是目录，建议两者都支持，实际 1.28 GB 包优先用本地 CLI 导入。
6. **AI 配置**：需要提供 `ZHIPU_API_KEY` 与模型 ID，才能完成 Phase 6 联调。

---

## 8. G0 数据包相关结论

- [x] 找到实际数据包：`/Users/a1-6/Downloads/apple_health_export/`
- [x] 原始数据未被覆盖、移动、修改或删除；55 个有效文件 SHA-256 复核一致
- [x] 已记录真实结构、大小、数量、时间范围和主要解析风险
- [x] 已确认顶层 `Record` 1,950,277 条、42 类、65 次运动、857 条 ActivitySummary
- [x] 已确认 CDA 冗余、ECG/GPX 为附属资产
- [x] 已识别无 ZIP、无稳定 Record UUID、跨设备步数重叠、睡眠分期重叠、百分比刻度等关键风险
- [x] 未开始 Phase 1，未安装依赖，未写入产品数据库
