# V4.0 Phase 4 Now 页面四扇区圆环交互

> 依据：《V4.0 健康系统前端交互整改指导书》§6（Phase 4，最高优先级）
> 执行时间：2026-12-21（Asia/Shanghai）· 起始 commit `69ce643`（Phase 3）
> 边界：**只改前端表现、交互与性能**；不改 V3.1 评分规则、权重、因子、后端数据结构与处理逻辑。
> 门禁说明：指导书要求 Phase 4 完成后暂停待审；用户已指示「每个 P 环节没有阻塞就照常继续执行」，因此本阶段交付后直接进入 Phase 5。

## 1. 结论

| 验收项（指导书 §12.2） | 结果 | 证据 |
|---|---|---|
| 被选扇区旋转到右侧 | 通过 | 四个维度实测，转后中心角与 3 点钟偏差 < 0.5°（smoke `picked: the segment is turned to three o'clock`、`{dim}: turned to three o'clock…`） |
| 左移与旋转同步且动画自然 | 通过 | 两个 transform 同为 `--duration-ring` 620ms + `--ease-spring`，同帧写入；ring probe settle 689.2–713.3 ms、88–96 帧、最差帧间隔 33.3–50.1 ms |
| 连接线准确连接选中扇区与详情面板 | 通过 | 起点 = 扇区外缘（误差 < 1.5px），终点 = 面板左缘（误差 < 1.5px），两端同高（smoke `picked: the connector runs from…`） |
| 中央数字切换为维度分数 | 通过 | `运动与体能 81.3`；单测断言该数字全页只出现 1 次，smoke 断言面板不含任何数字（`picked: the panel prints no figure the ring already shows`） |
| 维度信息渐入 | 通过 | 面板 `opacity` + `translate` 220ms；连接线 `opacity` + `stroke-dashoffset` |
| 能量条按维度分数充能 | 通过 | `scaleX(0.6542 / 0.8126 / 0.6253 / 0.5939)` = 后端分数 ÷ 100，无换算 |
| 下方因子信息随维度切换 | 通过 | 与 `GET /api/v1/v3/assessments/{dim}` 存储的因子名与分数逐项比对一致 |
| 点击空白或再次点击可复位 | 通过 | 环心、环外空白、再次点击同一扇区、环下标签、键盘 Space 五条路径均复位 |
| 快速切换维度不发生状态错乱 | 通过 | `reports/v4/burst_ab_cdp.mjs`：每次点击前重新取点，四连点最终落在最后一次点击的扇区（V3.2 同口径同样通过）；smoke 另测 90ms 间隔四连点 |
| 移动端布局可用 | 通过 | 390×844：面板移到环下、无连接线、环不左移、无横向溢出、底部栏不遮挡末行 |

单元测试 **88 通过 / 14 文件**（Phase 3 结束为 54 / 11）；`pnpm type-check`、`pnpm build` 通过；浏览器 smoke **71 PASS / 0 FAIL / 0 exception / 0 console error**。

## 2. 计划修改的文件（执行前声明）

### 新增

| 文件 | 职责 |
|---|---|
| `frontend/src/ringGeometry.ts` | 扇区角度（仅按权重）、圆角轮廓 path、命中区 path、最短转向、复位角 |
| `frontend/src/ringGeometry.test.ts` | 10 条：角度=权重、轮廓在 span 内、命中区更大且不越界、强调幅度、转到 3 点钟且最短路径、复位不空转 |
| `frontend/src/healthLayout.ts` | 环与面板如何分宽、环高、连接线两端坐标 |
| `frontend/src/healthLayout.test.ts` | 6 条：0–2400 每像素不溢出、平移量恰好让环居中、阈值处环宽无跳变、非法输入返回有限非负值 |
| `frontend/src/connectorGeometry.ts` | 连接线三次贝塞尔：两端水平出发/到达 |
| `frontend/src/connectorGeometry.test.ts` | 5 条：起止点、两端水平、控制点不越出两端包围盒、零长度有限 |
| `frontend/src/dimensionColors.ts` | 四个维度色 → 令牌；注释明确「身份色不是健康色」 |
| `frontend/src/factorOrder.ts` | 因子排序（参与评分优先 + 权重降序，稳定排序），面板摘要与因子卡片共用 |
| `frontend/src/metricIcons.ts` | 24 个注册指标的线性图标映射，未知指标回落通用图标 |
| `frontend/src/composables/useDimensionDetail.ts` | 维度详情读取：模块级缓存 + 并发合并 + 竞态保护 |
| `frontend/src/components/WeightedHealthRing.vue` | 四扇区绘制、选中态、整体平移与旋转、环心数字、环下标签、无障碍 |
| `frontend/src/components/RingConnector.vue` | 连接线 + 末端圆点，`opacity` + `stroke-dashoffset` 入场/渐出 |
| `frontend/src/components/DimensionDetailPanel.vue` | 维度名、评级、能量条、3 个最重因子的长度摘要 |
| `frontend/src/components/EnergyBar.vue` | `role="meter"` 能量条，`scaleX` + `transform-origin: left center` |
| `frontend/src/components/OverviewSummary.vue` | 环下：默认 2–3 条变化，选中后换成本维度因子 |
| `frontend/src/components/HealthOverview.vue` | 容器：测宽 → 布局 → 选中与转角 → 分发给环、连接线、面板 |
| `frontend/src/components/WeightedHealthRing.test.ts` | 14 条 |
| `frontend/src/components/HealthOverview.test.ts` | 11 条：默认态、选中、连接线坐标、无重复数字、单一请求、连续切换、连点、复位、移动端 |
| `reports/v4/burst_ab_cdp.mjs` | 连点同口径对照探针（fresh / stale 两种取点方式），对 V3.2 与 V4.0 各跑一轮 |
| `reports/v4/hitcover_cdp.mjs` | 命中覆盖探针：可见带上每个采样点的命中目标是否属于该扇区；复现「抬起后点原位置」场景 |

### 修改

| 文件 | 改动 |
|---|---|
| `frontend/src/views/CurrentStatusView.vue` | 243 → 105 行；`ScoreDonut` + `.donut-card` 换成 `HealthOverview`；变化卡片移入 `OverviewSummary` |
| `frontend/src/components/DimensionFactors.vue` | 自带 fetch 改为复用 `useDimensionDetail`（否则同一维度发两次请求）；排序改用 `orderedFactors` |
| `frontend/src/components/DimensionFactors.test.ts` | 增加 `resetDimensionCache()` 清理 |
| `frontend/src/components/RollingFigure.vue` | 去掉 `filter: blur(3px)`（4 处） |
| `reports/v3/browser_smoke_cdp.mjs` | 圆环断言改写（54 → 71 条）；移动端改按视口截图；新增底部栏不遮挡末行断言 |
| `reports/v4/ring_probe_cdp.mjs` | 选择器改 `.ring-hit`；签名改读 computed transform（path 静态）；每次点击前重新查命中点 |
| `reports/v4/measure_cdp.mjs` | `now` 选择器改 `.ring-shape`/`.ring-key`；`dimension` 页改为 `#/dashboard?dimension=recovery` |

### 删除

`frontend/src/components/ScoreDonut.vue`、`ScoreDonut.test.ts`、`frontend/src/donutGeometry.ts`、`donutGeometry.test.ts`；过期截图 5 张（`dashboard-*.png`，smoke 已改名）。

新增证据：`reports/v4/evidence/v4_ring.json`、`v4_timing.json`、`v4_burst.json`、`v32_burst.json`、`v4_hitcover.json`、`v32_hitcover.json`。`reports/v4/evidence/baseline_ring.json` 保持 Phase 0 原始记录未改。

## 3. 是否涉及评分、数据或接口层

**否。** 只读 `GET /api/v1/v3/dashboard/current-status` 与 `GET /api/v1/v3/assessments/{dim}`，两个端点的响应结构、字段与数值均未改动。前端对分数只做 `toFixed(1)` 显示舍入；能量条长度 = 后端分数 ÷ 100（`scaleX` 的比例换算，不是评分换算）；因子分数沿用后端 0–10 值并标注 `/ 10`。

## 4. 实现要点

### 4.1 角度只由权重决定
`spansFor(weights)` 只读权重：恢复 40% → 144°、运动 30% → 108°、行为 20% → 72°、压力 10% → 36°。分数不参与任何角度计算（单测 `never lets a score change an angle`）。颜色用维度色令牌，**不用分数映射色相**——V3.2 的红→黄→绿在 V4.0 改为身份色，smoke 断言同步改写。

### 4.2 动画只用 transform / opacity
- path 全部静态：选中不重建任何 `d`（单测 `never rebuilds a path`）。
- 平移在整环容器（`translateX`），旋转在 `.ring-turn`（`rotate`），环心 HTML 不旋转；两者同一时长与曲线，同帧写入。
- 实测确认 CSS `transform` 过渡在 SVG `<g>` 上可推进（86 帧中 40 个不同矩阵），因此旋转放在静态 path 外层而非外层 `<svg>`。
- 面板旁置时 `position: absolute`，打开不触发布局；移动端用 `grid-template-rows: 0fr → 1fr` 折叠。
- 全局 `prefers-reduced-motion` 把时长压到 0.01ms；组件内另有 `transition: none` 兜底。smoke 实测 reduced-motion 下 120ms 时已到位且不再变化。

### 4.3 连接线按终态解析计算
CSS 过渡中的变换值无法从页面读回实时值，因此连接线两端由 `connectorEnds(width, layout)` 从布局常量与**目标转角**直接算出，与环在同一帧写入，线不会追着扇区跑。起点 = 选中扇区外缘在 3 点钟位置（含 1.04 强调），终点 = 面板左缘，两端同高。

### 4.4b 选中发生在按下，而不是点击（2026-12-22 修正）

click 被派发到「按下时的元素」与「抬起时的元素」的最近共同祖先。圆环一被选中就开始转，所以一次按在扇区 1 上、抬起时已转到扇区 2 的按压，click 会落到环自身的背景上，被当成点了空白——**这次按压完全丢失**。实测连点四段时约三分之一概率发生。

改为按下即选中：读者手指下的那个扇区就是被选中的扇区，环转到哪里都无所谓。实测「按下扇区 1、抬起时已转到扇区 2」现在选中运动。smoke 有一条回归断言。

### 4.4 连续切换与防连点错乱
转角是**累加值**而非从 0 重算：切换维度时从当前角度走最短路径（`turnFor`），复位时回到最近的整圈（`restTurn`）。选中态与转角在容器里同步计算（`flush: 'sync'`），每次点击都从环当前状态重新定向，因此连点最终落在最后一次点击的扇区。

**关于 burst 的一处更正。** Phase 0 审计曾记录「连续点击最终停在最后一个扇区 ✓」（`frontend_audit.md` §7）；本阶段在给探针加上焦点模拟后重跑基线，得到 `picked: -1`，一度据此判断 V3.2 存在连点缺陷并称 V4.0 修复了它。同口径复测（`reports/v4/burst_ab_cdp.mjs`，对 V3.2 与 V4.0 用同一探针）证明该判断是错的：

| 点击方式 | V3.2 环 | V4.0 环 |
|---|---|---|
| 每次点击前重新取点（用户看到哪里点哪里） | 通过（`picked: 3`） | 通过（`picked: 3`） |
| 沿用静止时取好的坐标 | 失败（`picked: 2`） | 失败（`picked: -1`） |

失败的原因是探针而非环：两个环被选中后都会移动，第二次点击时环已不在取点时的位置，后续点击落到环背景上、复位了选中态（逐次点击的命中记录见 §5.2）。因此 **V3.2 没有连点缺陷，V4.0 也没有修复什么**；V4.0 的变化只是让环移动得更多（旋转 + 平移），沿用旧坐标的探针更容易落空。

### 4.4b Phase 0 记录的「抬起后点原位置会选中邻居」同样不成立
`frontend_audit.md` §5.4 记录：压力扇区（10%，最窄）抬起后，再点击它原来所在的位置会选中相邻的行为扇区。`reports/v4/hitcover_cdp.mjs` 按浏览器真实命中逐点核对，两个环在全部 5 个状态（静止 + 四个选中态）下都是 **0 抢占、0 未覆盖**（V3.2 每态 3153–3522 个可见带采样点，V4.0 每态 3522–3654 个）；再直接复现该场景——选中一个扇区后点击它被选中时所用的那个坐标——两版都只会「复位」或「无操作」，**从不选中邻居**（`defects: 0`，证据 `reports/v4/evidence/{v32,v4}_hitcover.json`）。

原因：V3.2 抬起扇区时把同一路径外移 12px 并在原位保留同形状的 `.donut-cap` 覆盖其上，原位置仍在被抬起扇区自己手里。V4.0 的命中区比可见带内外各宽 16 单位，选中态下强调 1.04 倍后仍在自身 span 内。

**一处行为差异（非缺陷，如实记录）**：V4.0 选中后环会左移 220px，原位置变成卡片空白。实测恢复维度（40%，环滑走后原位落在 `.ring` 容器而非 `<svg>` 上）点击原位**不复位**，需点环心、环外空白、环下标签或再点扇区；V3.2 环不平移，原位置永远可点。恢复是指导书 §6.10 要求的「点击圆环空白区域」，环已移走后的原位置不属于圆环空白，因此不构成缺失。

### 4.5 不重复显示同一数字
- 总分只在环心出现一次；选中维度后环心换成维度分，该维度的环下标签不再显示分数。
- 面板**不印任何数字**：评级用文字，分数用能量条长度表达，因子用名称 + 长度摘要；因子分数由环下卡片承担。
- `inferred_composite` 因子（压力维度的三项）不打印 `current_value`，因为它等于自身分数。
- 单测断言全页 `81.3` / `69.0` 只出现 1 次；smoke 断言面板文本不含任何 `\d+\.\d`。

### 4.6 无障碍
- 每个扇区 `role="button" tabindex="0"`，`aria-label` = 名称 + 权重 + 分数，`aria-pressed` 表达选中；环下标签是 `role="radiogroup"` / `role="radio"` + `aria-checked`。
- Enter / Space 触发；焦点描边仅在键盘聚焦时显示（`:focus-visible`），指针点击不留描边。
- 命中区 `hitPath` 比可见路径内外各宽 16 单位，10% 的压力扇区同样可点（smoke 实测真实指针点击成功）。
- 颜色不是唯一识别：选中态同时有 `aria-pressed`、环下标签高亮与「其余变灰」。
- 能量条 `role="meter"` + `aria-valuenow` / `aria-valuetext`；无分数时 `valuetext` 为「数据不足」且长度为 0，不画成 0 分。

## 5. 验证结果

### 5.1 自动化

| 项目 | 结果 |
|---|---|
| `pnpm vitest run` | 88 通过 / 14 文件 |
| `pnpm type-check` | 通过 |
| `pnpm build` | 通过（入口 CSS 14.30 kB；`CurrentStatusView` 20.33 kB） |
| `node reports/v3/browser_smoke_cdp.mjs` | 71 PASS / 0 FAIL / 0 exception / 0 console error |
| `node reports/v4/ring_probe_cdp.mjs --tag v4` | 4 次选中全部命中，burst `ok: true` |
| `node reports/v4/burst_ab_cdp.mjs`（V4.0 与 V3.2 各一轮） | 见 §5.2 |
| `node reports/v4/hitcover_cdp.mjs`（V4.0 与 V3.2 各一轮） | 两版 `defects: 0`，见 §4.4b |
| `git diff --check` | 干净 |

### 5.2 圆环计时对比（`reports/v4/evidence/baseline_ring.json` 与 `v4_ring.json`）

| 指标 | V3.2 基线（rAF 弹簧） | V4.0（CSS transform） |
|---|---|---|
| 选中 settle | 668.3–696.2 ms | 689.2–713.3 ms |
| 帧数 | 93–95 | 88–96 |
| 最差帧间隔 | 33.4 ms（4 次一致） | 33.3–50.1 ms |
| 动画期间重建 path | 每帧 4 个 `d`（344 坐标点） | 0 |

两栏**不是同口径**：基线一栏是 Phase 0 提交版 `baseline_ring.json` 的原始记录，测于页面报告自身 `hidden`、CSS 过渡不推进的环境（当时 V3.2 的环由 rAF 驱动，所以读数仍有效，但环境与 V4.0 不同）；V4.0 一栏测于焦点模拟后的可见页面。因此上表只说明「V4.0 的动画没有比基线更慢」，不能读作同环境下的精确差值。

**burst 同口径对照**（`reports/v4/burst_ab_cdp.mjs`，页面可见，每次 burst 前先做 4 轮选中/复位，两个环各跑 fresh / stale 两轮；结果存 `reports/v4/evidence/{v32,v4}_burst.json`）：

| 环 | 方式 | 每次点击命中的元素 | 最终选中 |
|---|---|---|---|
| V3.2 | fresh | `[0, 1, 2, 3]` | 压力（通过） |
| V3.2 | stale | `[0, 1, 2, 无命中点]` | 行为（失败） |
| V4.0 | fresh | `[0, 1, 2, 3]` | 压力（通过） |
| V4.0 | stale | `[0, 0, 2, 背景]` | 无（失败） |

两轮结果一致。V3.2 的 stale 一栏第 4 次「无命中点」是指取点扫描找不到该扇区（环已移动），V4.0 的第 4 次点到了 SVG 背景。Phase 0 提交版 `baseline_ring.json` 记录的 burst 为「3 个扇区、`ok: true`、settle 948.1 ms」；本阶段曾把它重跑成 `picked: -1`，那是同一探针在页面可见后的结果，属取点方式问题（见 §4.4）。该文件已 `git checkout` 还原为 Phase 0 原始记录，未提交改动。

### 5.3 页面计时对比（`reports/v4/evidence/{baseline,v4}_timing.json`，桌面）

| 页面 | core 基线 | core V4 | 节点数 基线 → V4 |
|---|---|---|---|
| now | 1859.9 ms | 1556.4 ms | 137 → 137 |
| dimension | 111.7 ms | 381.6 ms | 335 → 170 |
| trends | 119.2 ms | 116.7 ms | 605 → 580 |
| ai | 60.9 ms | 67.6 ms | 376 → 347 |
| profile | 137.2 ms | 118.3 ms | 528 → 495 |
| metric | 4801.9 ms | 2829.0 ms | 124 → 99 |

`now` 的 1.5 s 全部来自后端 `current-status` 冷启动（前端 75 ms 发出、1486 ms 返回），前端未新增阻塞。`dimension` 变慢是因为 V3.1 时该页只等维度详情一个请求，V4.0 的 `#/dashboard?dimension=` 要先等 `current-status`（热 358 ms）；节点数减半是维度详情页整页被环 + 面板取代。

### 5.4 截图

`docs/V4.0/screenshots/phase4/`：Now 默认态（桌面 + 移动）、恢复 / 运动 / 行为 / 压力四态（桌面）、运动选中（移动视口 + 滚到底）、reduced-motion；另有四页 × 桌面/移动的整页截图。同一套测试数据（评估日 2026-12-16）。

## 6. 已知问题与未完成项

| 编号 | 问题 | 影响 | 处理 |
|---|---|---|---|
| P4-1 | 移动端整页截图（`captureBeyondViewport`）会把固定底栏画在拼接位置，看起来像遮挡内容 | 仅截图观感；实测滚到底时页脚底边 771.7 px 在栏顶 773.2 px 之上，布局无遮挡 | smoke 移动端改用视口截图，并新增断言 `mobile: the bottom rail never covers the page's last line` |
| P4-2 | `now` 首屏数字受后端 `current-status` 冷启动（1.5–3.0 s）拖累 | 体验 | 属后端，Phase 7 评估预取；前端不缓存旧分数冒充当前值 |
| P4-3 | 面板内因子摘要与环下因子卡片同时出现同一因子名（数字不重复） | 轻微 | 面板摘要是长度图，卡片是数字；指导书 §6.8 要求「2–3 个最关键因子」，保留 |
| P4-4 | 未做触屏真实设备验证（headless 用 `mousePressed/Released` 模拟） | 触控区宽度按 16 单位外扩设计，实际手指命中率未测 | 记入 Phase 8 回归范围 |
| P4-5 | `reports/v4/migrate_tokens.py` 的 `LIVE` 列表仍含已删除的 `ScoreDonut.vue`、`DimensionDetailView.vue`、`FactorScoreCard.vue` | 历史脚本，不参与构建 | 不修（保留 Phase 1 当时的事实） |
| P4-6 | V3.2 与 V4.0 的圆环计时不是同环境测得（基线测于页面 `hidden`、V4.0 测于可见页面） | 只能判断「没有变慢」，不能给精确差值 | Phase 7 性能阶段用同一环境重测两版 |
| P4-7 | 沿用旧坐标的连点（stale）在两个环上都会落空 | 用户看到哪里点哪里不受影响 | 探针已改为每次点击前重新取点；见 §4.4 |

## 7. 下一阶段

Phase 5 Trends（指导书 §7）：按数据语义选图表类型（睡眠堆叠柱、心率平滑折线 + 基线带、日常活动柱、HRV 点阵、血氧点阵、运动柱、环境面积折线、八维雷达统一 0–100）；不引入第二套图表引擎；`smooth` 仅视觉插值、tooltip 显示真实采样值、缺失断开不补 0；作息热力图无前端数据源（R2）→ 空状态并说明。
