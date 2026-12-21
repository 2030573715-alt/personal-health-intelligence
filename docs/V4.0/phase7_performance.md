# V4.0 Phase 7 性能专项

> 交付时间：2026-12-21　范围：仅前端表现与性能；未改评分、权重、因子、后端与数据结构。

## 1. 结论

指导书要求「必须有测量，不接受主观感觉流畅」。本阶段先量出基线，再按实测结果改，改完同口径重测。

实测发现并修掉的四个问题：

| 问题 | 实测 | 处理 |
|---|---|---|
| **慢请求阻塞核心内容** | Profile 的记录区把 2.7 s 的 `devices` 与覆盖事实绑在同一个 `Promise.all`，读者等 2.7 s 才看到任何事实 | 事实先出（**116 ms**），来源后到 |
| **慢请求阻塞图表** | 指标页为等 `devices`（2.7 s）把整页压在 spinner 下，图表 **2858 ms** 才出现 | 图表不等设备数据（**158 ms**） |
| **布局跳动** | Now 页数据到达时内容区从 92px 长到 1016px，页脚被推下 **347px** | 骨架先占位，跳动 **0px** |
| **动画了布局属性** | 窄屏关闭面板时 `grid-template-rows` 让舞台高度在 188 ms 内变 **12 次**，每帧都重排 | 去掉过渡，高度只变 **1 次** |

实测结果：单元测试 **205 通过 / 19 文件**；浏览器 smoke **90 PASS / 0 FAIL / 0 exception / 0 console error**；`pnpm type-check`、`pnpm build` 通过；10 个页面 × 2 视口 **0 个资源加载失败、0 个异常、0 个控制台错误**。

## 2. 计划修改的文件（执行前声明）

### 新增

| 文件 | 职责 |
|---|---|
| `frontend/src/components/NowSkeleton.vue` | Now 页数据到达前的占位，尺寸与真实布局一致 |

### 修改

| 文件 | 改动 |
|---|---|
| `frontend/src/views/CurrentStatusView.vue` | 用骨架替换 spinner |
| `frontend/src/components/V3RecordSummary.vue` | 事实与来源分两步加载 |
| `frontend/src/views/MetricDetailView.vue` | 图表不等设备数据；设备说明后到 |
| `frontend/src/components/HealthOverview.vue` | 去掉 `grid-template-rows` 过渡 |
| `reports/v4/measure_cdp.mjs` | 修 profile 选择器；记录资源加载失败 |

**未改动**：后端任何文件；评分、权重、因子、导入逻辑。

## 3. 是否涉及评分、数据或接口层

**否。** 分层加载只改变请求的**先后**，不改变请求本身；页面显示的每个数值仍来自同一端点。

## 4. 实现要点

### 4.1 首屏分层（§11.1）

Now 页原来在数据到达前只有一个 spinner，所以内容出现时页面被推下去 924px。骨架按**实测尺寸**占位：

| 部分 | 尺寸来源 |
|---|---|
| 圆环 | `min(400px, 宽)` × 宽高比 360:320（与 `ringGeometry` 同一组常量） |
| 维度键 | 105×32px，间距 4px；实测三种宽度下真实键尺寸一致 |
| 日期行 | 132×20px |
| 变化卡 | 3 张 × 144px；窄屏单列 |
| 标题 | 45px（1440）/ 32px（820）/ 63px（390，两行） |

**不得显示看似真实的默认分数**：骨架只有空环轨道与空白块。实测加载期间 `document.body.innerText` **不含任何数字**（`/\d/.test(text) === false`），也没有任何按钮。

**骨架不冒充真实组件**：占位元素用 `sk-` 前缀，不复用 `.ring-key` / `.change-card` 等类名。改名前测量脚本的 `ready` 探针在 72 ms 就匹配到占位块——那个数字是假的。

### 4.2 慢请求不阻塞核心内容（§11.1）

两个页面都在等 `GET /v3/health-record/devices`（实测 **2.7 s**，是第二慢的端点）：

- **Profile**：`Promise.all` 拆成两步——`coverage` + `ai/status`（13 ms）先出事实，`devices` 后到补来源。加载期间「记录总数」显示 `—` 而不是 0。
- **指标页**：`devices` 从 `Promise.all` 移出，图表先画，设备标记与可比性随后补上；该调用失败时只让说明区少一行，不影响图表。

### 4.3 动画只用 transform / opacity（§11.2）

全站 `transition` / `animation` 审计结果：主路径全部合规（圆环的 `transform`、能量条与面板的 `transform`、淡入的 `opacity`、滚动数字的 `translate`）。

唯一真实违规是窄屏面板折叠的 `grid-template-rows`：实测 390 下关闭时舞台高度在 188 ms 内变化 **12 次**（645→541→499→…→404），820 下 11 次。去掉过渡后两种宽度都只变 **1 次**。面板内容仍淡入；1440 下面板是绝对定位，舞台高度不变。

`will-change` 全站未使用——圆环只有 4 段、无需常驻合成层。

### 4.4 Vue 渲染与清理（§11.3）

| 检查 | 结果 |
|---|---|
| 点选维度是否重建圆环 | 否。实测 4 个 `.ring-shape` 前后都是 4 个；被替换的是环下内容（变化卡 ↔ 因子卡），属正常切换 |
| `RollingFigure` 数字重建 | 是，但这是 `<Transition>` 的设计：旧字淡出、新字滚入 |
| 图表实例释放 | `MetricChart` / `TrendChart` 均在 `onBeforeUnmount` 调 `dispose()` |
| 观察器释放 | `HealthOverview` / `MetricChart` / `TrendChart` 均 `disconnect()` |
| 监听器释放 | `MetricChart` 的 `resize` 有 `removeEventListener`；`router.ts` 的 `hashchange` 是模块级单例，随应用生命周期 |
| 稳定 key | 圆环按 `dimension_key`、趋势卡按指标名、因子按 `factor_key` |

### 4.5 测量口径

`reports/v4/measure_cdp.mjs` 在每次运行时记录：shell 出现、core 出现、ready 出现、API 调用起止、节点数、横向溢出、**资源加载失败**、异常、控制台错误。探针在 `document.visibilityState !== 'visible'` 时拒绝测量——headless 页面 hidden 时 CSS 过渡不推进，计时会是假的。

## 5. 验证结果

### 5.1 页面计时（同机、同浏览器、同数据；`phase7-final_timing.json`）

| 页面 | 视口 | core 前 | core 后 | 说明 |
|---|---|---|---|---|
| metric | 桌面 | 2858.3 ms | **158.2 ms** | 不再等 devices |
| profile | 桌面 | 不可测¹ | **116.4 ms** | 事实不再等 devices |
| profile | 移动 | 不可测¹ | **104.4 ms** | 同上 |
| now | 桌面 | 2351.5 ms | 1419.9 ms | 全部是后端 `current-status` |
| now | 移动 | 415.1 ms | 553.7 ms | 同上，抖动范围内 |
| trends | 桌面 | 346.3 ms | 284.1 ms | — |
| trends | 移动 | 258.3 ms | 258.2 ms | — |
| ai | 桌面 | 57.6 ms | 67.2 ms | — |
| ai | 移动 | 58.7 ms | 66.7 ms | — |
| dimension | 桌面 | 521.1 ms | 411.3 ms | — |

¹ 测量脚本当时仍用已改名的 `.v3-record` 选择器，core 记为 None；修正后才有读数。

**Now 页的 core 时间全部在后端**：`current-status` 单独计时 12 次，中位数 **296 ms**（291–329）。页面上的 1419.9 ms 是该次调用 1299 ms 决定的，前端无可优化项。

**profile 的 ready 仍是 2856 ms**：那是 `devices` 的 2738 ms 决定的。事实已先出，来源列表随后补上——这是分层而非消除。

### 5.2 布局跳动（`now-shift` 实测）

| 视口 | 内容区高度变化（前 → 后） | 页脚位移（前 → 后） |
|---|---|---|
| 1440 | +614px → **−1px** | 0 → 0 |
| 820 | 未测 → **−2px** | 0 → 0 |
| 390 | +924px → **0px** | 347px → **0px** |

骨架与真实页面逐项对比：1440 下 707 vs 706 px，390 下 1016 vs 1016 px。

### 5.3 面板折叠（`panel-fold` 实测）

| 视口 | 方向 | 高度变化次数（前 → 后） |
|---|---|---|
| 390 | 关闭 | 12 → **1** |
| 820 | 关闭 | 11 → **1** |
| 1440 | 关闭 | 0 → 0（面板绝对定位） |

### 5.4 圆环交互（`phase7_ring.json`，1440 桌面）

| 指标 | V3.2 基线 | Phase 4 | Phase 7 |
|---|---|---|---|
| 单次点选稳定时间（均值） | 686.8 ms | 698.8 ms | 701.9 ms |
| 平均帧率 | 56.9–58.1 | 53.8–58.8 | 56.3–57.5 |
| 最差帧间隔 | 33.4 ms | 50.1 ms | 50.1 ms |
| 连点 4 段落在最后一段 | 是 | 是 | 是 |

V4 的圆环比 V3.2 多一次面板展开，稳定时间多约 15 ms（2%），在测量抖动范围内。

### 5.5 资源加载（§11.4）

10 个页面 × 2 视口：**0 个资源加载失败、0 个 4xx/5xx 响应、0 个异常、0 个控制台错误**。

### 5.6 自动化

| 项目 | 结果 |
|---|---|
| `pnpm vitest run` | 205 通过 / 19 文件 |
| `pnpm type-check` | 通过 |
| `pnpm build` | 通过 |
| `node reports/v3/browser_smoke_cdp.mjs` | 90 PASS / 0 FAIL / 0 exception / 0 console error |
| 后端文件改动 | 0 |

## 6. 已知问题与未完成项

| 编号 | 问题 | 影响 | 处理 |
|---|---|---|---|
| P7-1 | `GET /v3/health-record/devices` 实测 2.7 s | Profile 的来源列表要等它 | 前端已分层；根因在后端聚合查询，未改 |
| P7-2 | Now 页 core 1419.9 ms 由后端 `current-status` 决定 | 冷启动时约 3 s | 前端已加骨架；后端未改 |
| P7-3 | Profile 的 ready 仍 2856 ms | 来源列表晚到 | 事实已先出；消除需后端优化 |
| P7-4 | `background` / `color` 过渡（按钮与导航 hover） | 非 transform/opacity | 仅 hover 态、时长 120 ms，不在动画主路径 |
| P7-5 | 未做 CPU 6× 降速测试 | 低性能设备未覆盖 | 本机为 headless Chrome 159，未限速 |

## 7. 下一阶段

Phase 8 回归验证与交付验收（指导书 §12）：四份报告、截图目录、修改文件清单、新增依赖及原因、未完成项、§15 的 12 个问题、评分回归、144 个后端测试回归、敏感扫描、markdown 链接检查、`git diff --check`。
