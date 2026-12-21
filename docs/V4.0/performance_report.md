# V4.0 性能报告

> 交付时间：2026-12-21　测量环境：macOS，headless Chrome 159，Vite dev server `127.0.0.1:5173`，后端 `127.0.0.1:8000`，数据集 `data/phi.db`（评估日 2026-12-16）。

## 1. 结论

四个可核验的改善，全部来自测量而非主观判断：

| 改善 | 前 | 后 |
|---|---|---|
| 指标页图表出现 | 2858.3 ms | **158.2 ms** |
| Profile 记录事实出现 | 不可测（被 2.7 s 请求阻塞） | **116.4 ms** |
| Now 页数据到达时的布局跳动 | +924 px（390） | **0 px** |
| 窄屏面板关闭时的布局重排 | 188 ms 内 12 次 | **1 次** |

## 2. 测量方法

`reports/v4/measure_cdp.mjs` 通过 CDP 在页面内记录标记，不依赖驱动端时钟：

| 标记 | 含义 |
|---|---|
| `shell` | `.app-layout` 出现（框架与导航） |
| `core` | 该页核心内容出现 |
| `ready` | 该页可交互 |
| `secondary` | 次级内容出现 |

同时记录 API 调用起止、节点数、横向溢出、**资源加载失败**、异常与控制台错误。

**拒测条件**：页面 `visibilityState !== 'visible'` 时抛错——headless 页面 hidden 时 CSS 过渡不推进，计时会是假的。

**口径提醒**：`core` 的选择器随页面改版变过（profile 的 `.v3-record` 已改名），Phase 7 修正后才有读数；跨阶段的数字须同口径比较。

## 3. 页面计时

### 3.1 V3.2 基线 → V4.0 终态（桌面 1440×1100）

| 页面 | core 基线 | core 终态 | 节点 基线 → 终态 |
|---|---|---|---|
| now | 1859.9 ms | 1419.9 ms | 137 → 138 |
| trends | 119.2 ms | 284.1 ms | 605 → 607 |
| ai | 60.9 ms | 67.2 ms | 376 → 316 |
| profile | 137.2 ms | 116.4 ms | 528 → 612 |
| metric | 4801.9 ms | 158.2 ms | 124 → 99 |

### 3.2 逐项说明

- **metric 4801.9 → 158.2 ms**：基线含 ECharts 整包（1.13 MB）解析与一次 2.7 s 的 `devices` 阻塞。V4.0 改为按需引入（576 kB）并让图表不等设备数据。
- **trends 119.2 → 284.1 ms**：口径变了。基线的 `core` 是旧卡片的 DOM 出现；现在 `core` 是 `.trend-card`、`ready` 是首张 canvas，且新增 8 个基线请求与 overview 请求。**不是同口径，不能读作变慢**。
- **profile**：基线 137.2 ms 是旧版 DOM 出现；现在 `core` 是记录事实（116.4 ms）、`ready` 是来源列表（2856 ms，受 2.7 s 的 `devices` 决定）。
- **now 1419.9 ms**：全部是后端 `current-status`（该次 1299 ms）。该端点单独计时 12 次，中位数 **296 ms**（291–329）。

### 3.3 2026-12-22 的调整带来的额外请求

睡眠卡改显示「每天的平均睡眠时长」后，上一周期需要同一口径的日值，因此 Trends 多一次请求：`GET /api/v1/metrics/sleep_total/series?window=…&end_date=…`。

| | 调整前 | 调整后 |
|---|---|---|
| Trends 桌面 core | 284.1 ms | 307.9 ms |
| Trends 移动 core | 258.2 ms | 259.5 ms |
| Trends 请求数 | 13 | 14 |
| 新请求自身耗时 | — | 15–17 ms |

页面不等待这次请求：睡眠卡的主数字（当前窗口的平均）立即出现，上一周期与变化百分比随后补上。

### 3.4 移动端 390×844

| 页面 | core 基线 | core 终态 |
|---|---|---|
| now | 709.4 ms | 553.7 ms |
| trends | 136.1 ms | 258.2 ms |
| ai | 64.5 ms | 66.7 ms |
| profile | 134.2 ms | 104.4 ms |

## 4. 首屏加载策略（§11.1）

| 层级 | 状态 |
|---|---|
| 框架与导航先出现 | `shell` 26–43 ms |
| 骨架占位先出现 | Now 页 `NowSkeleton`，占位与真实布局逐项对齐 |
| 核心评分就绪后填入 | 骨架期间页面**不含任何数字**（`/\d/.test(text) === false`） |
| 次级内容延后 | 指标页的设备说明、Profile 的来源列表在核心内容之后 |
| 非首屏按需加载 | 因子卡 `defineAsyncComponent`；图表 chunk 仅在 Trends/指标页加载 |

**布局跳动**：骨架与真实页面逐项对比，1440 下 707 vs 706 px、390 下 1016 vs 1016 px；页脚位移由 347 px 降为 0。

## 5. 动画性能（§11.2）

| 检查 | 结果 |
|---|---|
| 主路径动画属性 | `transform` / `opacity` / `translate` |
| 布局属性动画 | 已清零（唯一一处 `grid-template-rows` 已移除） |
| `will-change` | 全站未使用——圆环仅 4 段，无需常驻合成层 |
| SVG 动画 | 只更新 transform；路径不重建 |
| 图表不因无关状态重绘 | `MetricChart` 的 `setOption(…, true)` 仅在数据变化时调用 |
| `prefers-reduced-motion` | smoke 三条断言：立即落位且不再移动 |

## 6. Vue 渲染与清理（§11.3）

| 检查 | 结果 |
|---|---|
| 点选维度是否重建圆环 | 否：4 个 `.ring-shape` 前后均为 4 个 |
| 图表实例释放 | `MetricChart` / `TrendChart` 在 `onBeforeUnmount` 调 `dispose()` |
| 观察器释放 | 三处 `ResizeObserver` 均 `disconnect()` |
| 监听器释放 | `MetricChart` 的 `resize` 有 `removeEventListener` |
| 列表 key | 按 `dimension_key`、指标名、`factor_key` |

## 7. 圆环交互

`reports/v4/evidence/{baseline_ring,v4_ring,phase7_ring}.json`，1440 桌面：

| 指标 | V3.2 基线 | Phase 4 | Phase 7 |
|---|---|---|---|
| 单次点选稳定（均值） | 686.8 ms | 698.8 ms | 701.9 ms |
| 平均帧率 | 56.9–58.1 | 53.8–58.8 | 56.3–57.5 |
| 最差帧间隔 | 33.4 ms | 50.1 ms | 50.1 ms |
| 连点 4 段落在最后一段 | 是 | 是 | 是 |

V4 比 V3.2 多一次面板展开，稳定时间多约 15 ms（2%）。

## 8. 资源与错误

| 项 | 结果 |
|---|---|
| 资源加载失败 | **0**（10 页面 × 2 视口） |
| 4xx / 5xx 响应 | **0** |
| 运行时异常 | **0** |
| 控制台错误与警告 | **0** |
| 图表 chunk | 1.13 MB → 576.26 kB（gzip 193.41 kB） |
| Now / AI / Profile 是否加载图表代码 | 否（实测网络请求 0 个图表 chunk） |

## 9. 已知问题

| 编号 | 问题 | 影响 | 处理 |
|---|---|---|---|
| P-1 | `GET /v3/health-record/devices` 2.7 s | Profile 来源列表、指标页设备说明晚到 | 前端已分层；根因是后端聚合查询 |
| P-2 | `current-status` 冷启动约 3 s | Now 页首屏 | 前端已加骨架；后端未改 |
| P-3 | 未做 CPU 降速测试 | 低性能设备未覆盖 | 本机未限速 |
| P-4 | trends 的 core 与基线不同口径 | 无法直接比较 | 口径变化已在上文说明 |

## 10. 复现步骤

```bash
# 页面计时（需 Vite 5173、后端 8000、Chrome CDP 9222）
node reports/v4/measure_cdp.mjs --tag run

# 圆环交互
node reports/v4/ring_probe_cdp.mjs --tag run

# 浏览器验收
node reports/v3/browser_smoke_cdp.mjs
```
