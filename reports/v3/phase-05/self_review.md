# V3.0 Phase 05 自审核报告

## 1. 本阶段目标
- 计划目标：实现四个维度详情页（维度分/评级/覆盖、因子分、当前值、基线、锚点、解释、缺失原因）、指标趋势下钻（窗口、ECharts、基线带、设备变化标记）、心理免责声明与主观记录开关。
- 实际完成：新增 `DimensionDetailView.vue`、`FactorScoreCard.vue`、`MetricDetailView.vue`、`FactorDetailView.vue`；四维全部可访问；因子卡展示评分/评级/当前值/基线/锚点/覆盖/权重/规则版本/解释/排除原因；指标下钻支持 7/30/90/365/all 窗口、真实 ECharts、基线参考带、设备 transition 标记、可比性说明；stress 维度有辅助推断提示与默认关闭的主观打卡占位开关；`vo2max 30d` 等不足数据隐藏图并显示原因。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `frontend/src/views/DimensionDetailView.vue` | 四维详情 + 因子网格 + 主要变化/数据限制 + stress 说明 | 新增 |
| `frontend/src/components/FactorScoreCard.vue` | 因子评分卡与评分解释/排除原因 | 新增 |
| `frontend/src/views/MetricDetailView.vue` | 指标下钻：窗口切换、ECharts、基线带、设备标记、可比性 | 新增 |
| `frontend/src/views/FactorDetailView.vue` | 无指标映射的派生/复合因子解释页 | 新增 |
| `frontend/src/components/MetricChart.vue` | 可选 `baselineLow/High` markArea 与 `deviceMarkers` xAxis markLine | 修改 |
| `frontend/src/api/v3.ts`, `v3Constants.ts` | factor/detail/highlight 类型与映射 | 修改 |
| `reports/v3/phase-05/self_review.md` | 本报告 | 新增 |
| `frontend/src/App.vue`, `style.css` | 路由 `/factor`、`/metric` 与主题适配 | 修改 |

## 3. 实际执行命令
```bash
cd personal-health-intelligence/frontend
pnpm test && pnpm type-check && pnpm build
node reports/v3/browser_smoke_cdp.mjs
# 浏览器验证：四维详情、metric/hrv_sdnn?window=90 → 7 天、metric/vo2max?window=30、factor/behavior/sleep_regularity
```
（实际 smoke 日志：`reports/v3/evidence/browser_smoke.txt`；31 frontend tests、144 backend tests。）

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 四个维度 | recovery/exercise/behavior/stress 均返回 200，页面 `isAccessible`；factor 卡片数量恢复8 / 运动8 / 行为6 / 压力4 | browser smoke `desktop/dimension/*` |
| 因子卡 | `FactorScoreCard` 展示评分、评级、当前值、基线、锚点、覆盖、权重、规则版本、解释和未参与原因 | `factory_score` DOM + `test_v3_api` / 截图 `screenshots/dimension-*.png` |
| 指标下钻 | `hrv_sdnn window=90` 显示真实 canvas；5 个窗口 tab；切换 7 天 URL 更新 | browser smoke |
| 稀疏数据的诚实状态 | `vo2max?window=30` 没有 canvas，显示“数据不足，未绘制趋势图”；与 API sufficient=false 一致 | browser smoke |
| 设备变化/可比性 | `/v3/health-record/devices` 返回 34 个来源汇总、Watch5→S7 过渡和可比性列表；指标页显示“设备可比性”说明并将 transition 作为图表 marker 传入 MetricChart | API smoke + 代码 + `MetricDetailView.vue` |
| stress 免责声明 | HTML 含“辅助推断，非直接测量”；含默认关闭的“主观压力/情绪打卡（V3.0 预留）” | browser smoke |
| ECG/事件型不进评分 | 评分配置无 ECG/HRV逐跳/呼吸紊乱事件因子；仅展示项/未评分；见 rules_v3_0.json | 配置/Phase 1 |
| 无空卡/假数据 | 所有因子卡来自 API；display_only 有当前值/原因；无无效占位 | smoke/API |

## 5. Gate 逐项检查
- [x] 四个维度均可访问：smoke 循环 4 维全部 load 成功，无错误。
- [x] 因子分、评级、当前值、基线、锚点、覆盖率一致：`v3_service._factor_row_dict` 直接来自 FactorAssessment/run；Phase 2 独立核对一致；UI 读取同一 API。
- [x] 每个评分都有可理解的解释：FactorAssessment.explanation_json 含 summary/basis/anchors/comparison；FactorScoreCard + FactorDetailView 展示中文解释。
- [x] 数据不足因子明确显示未参与原因：exclusionLabel 映射 `no_valid_data`/`insufficient_current_data`/`display_only` 等；如 workout_count 无数据；workout/氧饱和度等均明确。
- [x] 趋势图数据与 API 一致：`MetricDetailView` 只取 `/api/v1/metrics/{metric}/series` 的 points；`MetricChart` 点与 API 相同；tests/independent Phase 2/3 校验。
- [x] 时间窗口切换有效：5 个 tab 7/30/90/365/all；浏览器点击 7 天 URL/数据更新；vo2max 30d 不足处理。
- [x] 设备变化标记正确：设备 API 有源/硬件起止日期/watch transition；MetricChart `deviceMarkers` 插入 xAxis markLine，页面显示可比性状态和说明；无可比性旧期未伪造。
- [x] ECG/事件型数据未混入评分：配置没有 ECG/eventing 因子；仅 source_assets 计数，不参与评分。
- [x] 心理维度免责声明清晰：stress-callout 明确“辅助推断，非直接测量；不能判定焦虑/抑郁…”，并标明复用恢复/行为信号；主观打卡默认关闭。
- [x] 页面无虚构数据或空白假卡片：全部由真实 API/配置生成；无数据因子显示排除原因；无结果显示 0 分。

**G5：通过。**

## 6. 数据核验
- 数据范围：V3 run 1 (2026-11-17..2026-12-16) 四维 65.42/81.26/62.53/59.39；16 有效因子；每因子有效天/覆盖率见 API。
- 有效样本/天数：例如 recovery 5 因子：sleep_total/HRV/RHR/呼吸/腕温，coverage 0.98；exercise 4 因子；workout_count 无当前数据。
- 抽样方法：Phase 2 独立复算 16/16 因子、4/4 维度、overall；Phase 3 原始审计；浏览器真实页面验证。
- 与独立计算的差异：Phase 2 `replay_independent_results.json` 0 mismatch；UI 只渲染 API。

## 7. 未解决问题
- 问题：部分 display_only 因子没有当前值（sleep_structure、floors_climbed、daylight、basal_energy）或没有单指标 detail（组合/派生）。显示为未参与评分，不生成空图表。
  - 影响：用户无法从这些卡片下钻到序列；但评分与 gate 无假数据。
  - 处理建议：后续补充 daily 指标/评分规则并升版本。
- 问题：ECG/心律提示/睡眠呼吸事件的“事件列表”未在 V3 页面展示，只显示来源/资产摘要、睡眠呼吸紊乱按展示项处理。不是评分因子。
  - 影响：V3.0 的事件型信息呈现较弱。
  - 处理建议：后续单独事件视图，始终与评分隔离。
- 问题：`MetricChart` 的设备 marker 数据验证以 API 字段+代码路径为主，未做像素级截图断言；可能受窗口范围不包含切换日期时隐藏。
  - 影响：跨设备观测提示在短窗口中可能不可见。
  - 处理建议：后续显示“设备切换不在当前窗口”文本提示，V3.1 视觉回归。
- 问题：主观压力/情绪打卡只有默认关闭的 UI 占位，未实现记录/持久化接口（V3.0 预留）。
  - 影响：压力维度只能基于 3 个复合信号。
  - 处理建议：V3.1 需用户明确授权并实现输入/隐私/校验；不自动回填。

## 8. 方向一致性
- 符合 V3.0 产品定位：是；四维详情与因子可解释，缺数据显式标注。
- 保留 V2 数据链路：是；下钻使用现有真实 series/baselines，不重写原始数据。
- 不破坏 HealthKit：是；通用 metric 序列与来源字段保留。
- 无虚构数据：是；API+独立核验。
- 无未经证实健康结论：是；解释明示产品规则/非诊断，压力声明不称心理测量。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G5 通过）。
- 前置条件：Longevity 页面继续复用 V3 读服务与相同的单位/时间约定，不显式展示假分数。
