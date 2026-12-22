# V4.0 前端交互整改 · 实施报告

> 交付时间：2026-12-21　基线：`2b48968`（V3.2）　终态：`8236009`（Phase 7）
> 范围：仅前端表现、交互与性能。未改评分规则、权重、因子、后端数据逻辑与数据结构。

## 1. 结论

四个页面全部完成整改，9 个提交，每个阶段独立可回滚。

| 阶段 | commit | 内容 |
|---|---|---|
| 0 审计 | `8843941` | 前端审计、基线截图与计时 |
| 1 令牌 | `73a6e57` | 设计令牌、纯白画布、移除 Element Plus |
| 2 侧栏 | `8b328e8` | 四入口窄栏导航 |
| 3 收敛 | `69ce643` | 四个主页面、旧入口处理 |
| 4 圆环 | `eed3fbb` | 四扇区圆环、详情面板、连接线、能量条 |
| 5 图表 | `47d3c47` | 按数据性质选图的多类型图表系统 |
| 6A AI | `83c9741` | 结论优先的洞察页 |
| 6B Profile | `8aa81e5` | 每条信息只出现一次，不隐藏数据来源 |
| 7 性能 | `8236009` | 实测驱动的四处优化 |

**验证**：单元测试 205 通过 / 19 文件；后端 144 通过；浏览器 smoke 90 PASS / 0 FAIL / 0 exception / 0 console error；`type-check`、`build` 通过；独立评分复核 `ok: true`、0 处不符。

## 2. 指导书 §15 的 12 个问题

### Q1 是否保证评分规则、权重、因子与后端数据逻辑完全未改？

**是。** `git diff --name-only 2b48968 HEAD -- backend/` 为**空**；9 个提交改动 197 个文件，分布为 `docs/V4.0/` 78、`frontend/src/` 72、`reports/` 45、`frontend/package.json` 与 lock 2，**`backend/` 为 0**。

前端对分数只做显示舍入（`toFixed(1)`）与能量条归一化（`value / 100`），全站无加权、求平均或重算。详见 `score_regression_report.md`。

### Q2 四维圆环扇区角度是否由权重计算？如何验证 40/30/20/10？

**是。** `ringGeometry.ts` 的 `spansFor(weights)` 把每个权重换算成角度：`weight / total × 360`。分数从不改变角度。

实测（从浏览器已绘制的 path 读回、以圆心为极点求角）：

| 扇区 | 权重 | 实测跨度 | 权重对应角度 | 差 |
|---|---|---|---|---|
| 恢复 | 0.4 | 141.36° | 144° | −2.64° |
| 运动 | 0.3 | 105.36° | 108° | −2.64° |
| 行为 | 0.2 | 69.36° | 72° | −2.64° |
| 压力 | 0.1 | 33.36° | 36° | −2.64° |

四段比例 **4 : 3 : 2 : 1**，每段比权重值少 2.64°——那是段间留白（`GAP = 5`），四段合计 349.44°。

### Q3 维度分数和权重是否严格区分？

**是。** 角度只由权重决定；分数只决定环心数字、键上的数字与能量条长度。`segmentLabel` 把两者写在同一句里但分开表述：「运动与体能，权重 30%，81.3 分」。

### Q4 圆环选中态是否完成左移、旋转、连接线、数字切换、能量条与因子替换？

**全部完成。** 每项都有 smoke 断言：

| 动作 | 实测 |
|---|---|
| 左移 | `slideX: -220` |
| 旋转到三点钟 | 四个维度转角 18° / −108° / 162° / 108°，均落到三点钟 |
| 连接线 | 起点为扇区外缘、终点为面板左缘 |
| 数字切换 | `运动与体能 81.3` |
| 能量条 | `scaleX(0.8126)` |
| 因子替换 | 因子名与顺序按权重 |

### Q5 快速连续点击不同扇区是否通过测试？

**是。** 连点四段（每段间隔 110 ms）落在最后一段。Phase 4 的探针在动画中取点会偶发落空（约 25%），已改为每次按下后核对浏览器实际派发的目标、未命中则重新取点；环不动时 20/20 全部命中。

### Q6 Trends 的每种图表是否由真实数据类型决定？

**是。** 规则只看两件事：后端注册表里该指标是「日累计」还是「日水平」，以及期间测了多大比例的日子。

实测 90 天窗口：**8 折线 / 5 柱状 / 3 点阵 / 1 堆叠 / 1 雷达**。

### Q7 平滑曲线是否仅改变视觉路径，而没有改写原始数据？

**是。** `smooth: true` + `smoothMonotone: 'x'`；`data` 数组始终是后端原值。实测：平滑前后非空值序列完全一致；16 张图的每个点都能在 API 该日期上找到，0 处不符、0 个虚构值、0 个丢点；tooltip 打印的是该日真实采样值。

### Q8 四个页面是否全部执行标签精简？

**是。**

| 页面 | 删除的标签 |
|---|---|
| Now | 环内重复的评级、过程量、英文眉题 |
| Trends | 每卡底部的「查看 X 每日值」按钮 |
| AI | `Prompt`、`Token`、`请求 ID`、重复的模型 ID、整段重复的回答 |
| Profile | 接口路径、`source_hash`、`daily_metrics`、后端 key、重复的覆盖口径 |

### Q9 全局是否统一使用设计令牌？

**是。** 全站硬编码颜色 **0 处**（`tokens.css` 除外）。canvas 无法解析 `var()` / `color-mix()`，由 `chartTheme.ts` 经一次性探针元素转成 `rgb()`。

**例外**：`MetricDetailView` 与 `FactorDetailView` 有 44 处原始像素值（间距、圆角、字号），是 V3.2 遗留页面，本阶段未重写。见 §6 的 V-1。

### Q10 性能优化前后测量数据是什么？

| 项 | 前 | 后 |
|---|---|---|
| 指标页图表出现 | 2858.3 ms | **158.2 ms** |
| Profile 记录事实出现 | 被 2.7 s 请求阻塞 | **116.4 ms** |
| Now 页布局跳动（390） | +924 px | **0 px** |
| 窄屏面板关闭的布局重排 | 188 ms 内 12 次 | **1 次** |
| 图表 chunk | 1.13 MB | 576.26 kB（gzip 193.41 kB） |

详见 `performance_report.md`。

### Q11 桌面端和移动端是否均通过验收？

**是。** 桌面 1440×1100 与移动 390×844 两种视口：7 个路由均无横向溢出；圆环四段均在视口内；底栏不遮页脚；smoke 90 条全过。Profile 另测 820 宽。

### Q12 还有哪些未完成项、已知问题或视觉妥协？

见 §6。共 9 项，其中 3 项需要后端配合才能关闭。

## 3. 修改文件清单

自基线 `2b48968` 起，前端源码 **新增 37 / 修改 24 / 删除 11**。

### 新增（37）

| 文件 | 职责 |
|---|---|
| `styles/tokens.css` | 设计令牌 |
| `charts/echarts.ts`、`charts/options.ts`、`charts/options.test.ts` | ECharts 按需注册与五种图的 option |
| `chartTheme.ts` | 令牌 → canvas 可画的值 |
| `ringGeometry.ts`、`healthLayout.ts`、`connectorGeometry.ts`、`dimensionColors.ts`、`factorOrder.ts`、`metricIcons.ts` | 圆环几何、布局、连接线、配色、排序、图标 |
| `composables/useDimensionDetail.ts` | 维度详情共享读取 |
| `components/WeightedHealthRing.vue`、`RingConnector.vue`、`DimensionDetailPanel.vue`、`EnergyBar.vue`、`OverviewSummary.vue`、`HealthOverview.vue` | Now 页圆环体系 |
| `components/TrendChart.vue`、`TrendCardItem.vue` | Trends 图表与卡片 |
| `components/NowSkeleton.vue` | 首屏骨架 |
| `trendCharts.ts`、`trendModel.ts`、`insightModel.ts`、`recordModel.ts`（各带测试） | 图表决策、页面内容、洞察排版、档案分组 |
| `api/baselines.ts` | 个人基线取数 |

### 删除（11）

`ScoreDonut.vue`、`ScoreDonut.test.ts`、`donutGeometry.ts`、`donutGeometry.test.ts`、`DashboardView.vue`、`DimensionDetailView.vue`、`DimensionView.vue`、`TrendsView.vue`、`TrendTag.vue`、`TrendMiniChart.vue`、`FactorScoreCard.vue`

### 依赖变更

| 变更 | 原因 |
|---|---|
| 移除 `element-plus` | 组件库自带一套视觉语言，与「纯白画布 + 浅色毛玻璃」冲突；所需控件（按钮、标签、表格）已用令牌重写 |
| 新增 `lucide-vue-next` | 统一的线性图标体系；指导书 §14.1 要求「精致的线性图标」 |

## 4. 交付物

| 文件 | 内容 |
|---|---|
| `docs/V4.0/implementation_report.md` | 本文件 |
| `docs/V4.0/visual_regression.md` | 视觉一致性、27 张截图、§12.2 清单逐项 |
| `docs/V4.0/performance_report.md` | 测量方法、计时对比、动画与清理审计 |
| `docs/V4.0/score_regression_report.md` | 评分一致性证据与独立复核 |
| `docs/V4.0/screenshots/final/` | 27 张交付截图 |
| `docs/V4.0/phase{4,5,6a,6b,7}_*.md` | 各阶段报告 |
| `docs/V4.0/frontend_audit.md` | Phase 0 审计 |

## 5. 验证总览

| 项目 | 结果 |
|---|---|
| `pnpm vitest run` | 205 通过 / 19 文件 |
| `pnpm type-check` | 通过 |
| `pnpm build` | 通过 |
| `backend/.venv/bin/pytest` | 144 通过 |
| `node reports/v3/browser_smoke_cdp.mjs` | 90 PASS / 0 FAIL / 0 exception / 0 console error |
| 独立评分复核 | `ok: true`，0 处不符 |
| 敏感扫描 | `ok: true`，0 发现，`.env` 未被跟踪 |
| 资源加载失败（10 页面 × 2 视口） | 0 |
| 后端文件改动 | 0 |

## 6. 未完成项与已知问题

| 编号 | 问题 | 影响 | 处理 |
|---|---|---|---|
| V-1 | `MetricDetailView` / `FactorDetailView` 有 44 处原始像素值 | 与令牌体系不完全一致 | 未改。批量替换时脚本破坏了 CSS，已从 HEAD 完整恢复并验证 90 条 smoke 重新通过 |
| R-1 | 极低/极高分与总分边界样本未覆盖 | 评分回归只验证了 2 组 | 构造样本需写入合成每日指标，会触碰数据层 |
| P-1 | `GET /v3/health-record/devices` 实测 2.7 s | Profile 来源列表、指标页设备说明晚到 | 前端已分层；根因是后端聚合查询 |
| P-2 | `current-status` 冷启动约 3 s | Now 页首屏 | 前端已加骨架；后端未改 |
| V-2 | 「设备变化与可比性」里的指标名是 backend key | 读者看到代码 | 后端该字段只给 key |
| V-3 | 导入历史的 `source_kind` 显示 `directory` | 英文值 | 后端原值 |
| V-4 | 作息热力图无数据源 | 指导书 §7.2 的热力图未实现 | 后端无逐日序列 |
| V-5 | 睡眠堆叠四段同色相，相邻对比度 1.32:1 | 颜色本身分不开 | 柱宽 ≥6px 时段间加 1px 分隔线；窄屏靠图例与 tooltip |
| P-3 | 未做 CPU 降速测试 | 低性能设备未覆盖 | 本机 headless Chrome 159 未限速 |

## 7. 2026-12-22 按反馈的三组调整

| 页面 | 调整 |
|---|---|
| Trends | 标题下的说明删除；睡眠卡改显示**每天的平均睡眠时长**（上一周期同口径），柱状图不变；本窗口无数据的卡片不再占网格，收在板块最后横排成「N 项无记录」 |
| AI | 标题下的说明、「生成洞察」下的说明、整块状态面板删除；AI 可用性仍由标题右侧标签显示，「AI 读取范围」移入折叠区 |
| Profile | 标题下的说明、「数据来源与覆盖」副标题、「AI 读取范围」一行删除 |

睡眠卡的上一周期不能用后端的 `reference_value`（那是中位数，与日均值口径不同），因此前端另取上一窗口的日值求平均；已核对该序列的中位数与后端 `reference_value` 完全一致。新增请求实测 15–17 ms，页面不等待它（上一周期与变化百分比随后补上）。

## 8. 2026-12-22 的第二组调整

| 页面 | 调整 |
|---|---|
| Trends | 睡眠卡改用**小时**（卡片数字、纵轴、tooltip 一致）；卡片上的解释文字全部删除；空卡片回到网格内；超过三张卡片的板块改为**堆叠环**；柱状图加**方框框住指针所在的柱子** |

堆叠环与方框的交互参考 Bencho "Carousel" 与 "Stacked bars"（MIT, bencho.dev/licence），几何按本项目的卡片尺寸重算。

顺带修掉两处真实缺陷。**V4-KI-13**：`fecd1c3` 把 `AiView.vue` 的 `<style scoped>` 写了两遍，整块作用域样式失效（两张生成卡片堆叠而非并排）。**V4-KI-12**：圆环在按下与抬起之间转动，click 落到环自身背景上被判成「点了空白」，这次按压完全丢失，连点四段时约三分之一概率发生。改为按下即选中。

## 9. 一处需要说明的自我修正

Phase 8 审计发现 V-1 后，尝试用脚本把等于令牌的像素值批量替换。脚本的正则回调返回了 `<re.Match object>` 文本，写坏了两个文件的 CSS，导致指标页无法加载（控制台 `Failed to fetch dynamically imported module`）。

**处理**：`git checkout` 从 HEAD 完整恢复两个文件，验证指标页恢复正常（canvas 与 5 个窗口标签就位、控制台干净）、smoke 回到 90 PASS。V-1 保持未改并记入本报告。
