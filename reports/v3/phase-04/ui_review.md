# V3.0 Phase 04 — 首页「当前状态」UI 评审

- 范围：V3 新首页、四瓣花、当前状态 API、重点变化、数据说明。
- 证据：`reports/v3/evidence/browser_smoke.txt`（30 PASS / 0 FAIL，1440/390）、`reports/v3/screenshots/`。
- 主要截图：`../screenshots/dashboard-desktop.png`、`../screenshots/dashboard-mobile.png`、`../screenshots/dashboard-dark-desktop.png`。

## 1. 实现

- 新 `CurrentStatusView.vue` → `GET /api/v1/v3/dashboard/current-status`：一句话结论、68.99/100「一般」、4/4 维度有效、数据截至 2026-12-16、有效权重 1.0、数据覆盖 98.9%、3 条重点变化、数据说明。
- `HealthFlower.vue`：独立 Vue + **SVG path** 四瓣花（非 ECharts 雷达图）；4 个花瓣分别代表 recovery/exercise/behavior/stress；花瓣颜色按 score 从红→黄→绿，数据不足使用灰色斜线 pattern 且不显示假分；中心显示总分/评级；每瓣 `role=button`、tabindex、aria-label、Enter/Space、hover/focus tooltip；移动端点击。单测：`HealthFlower.test.ts` 2 passed。
- 变化卡：来自 `/v3/insights/highlights?window=90`，每条含发生什么、当前值、上一周期、差值/百分比、覆盖/有效天、连续同侧天数（仅真实计算时显示）、趋势方向与关注原因。当前 3 条：静息心率（走弱）、环境音量（走弱）、HRV（波动）。
- 数据说明：最新导入、数据区间、设备摘要、算法/规则版本、评分说明与 caveats；缺失维度明确说明未按 0 分。
- 视觉：`glass-card` 半透明、backdrop-filter、高光边框、柔和阴影、渐变背景；`@supports not (backdrop-filter)` 提供不透明降级。`style.css` 增加 CSS 变量、`prefers-color-scheme: dark` tokens 与 `prefers-reduced-motion: reduce` 全局降级。
- 导航：一级 5 个模块（当前状态/长期趋势/AI 洞察/健康档案 + 四维评估组）；移除了五维导航，旧 V2 页面代码保留为 legacy 不进入导航。

## 2. 真实数据与 10 秒测试

- 首屏（1440）同时给出：标题「当前状态」、一句话状态、69.0（显示一位小数）总分和评级「一般」、数据截至 2026-12-16、完整度 4/4、四瓣分数（65/81/63/59）与「恢复/运动/行为/压力」、3 条重点变化。按内容层次能从大标题到分数/花瓣/变化顺序读出。
- 浏览器 smoke 在页面导航后约 1.6s 内已检测到「最值得关注的变化」并读取到 69.0 与四瓣；所有数字来自真实 API；未用静态数组。
- 移动 390：四瓣花完整显示、无横向溢出；smoke 以 `dispatchEvent(click)`（不依赖 hover）点击花瓣并成功进入 `#/assessment/exercise`。
- 深色：emulate `prefers-color-scheme: dark` 后 `--v3-bg=#0c111a`，glass card 使用暗色背景，文字保持可读。
- 减弱动态：emulate `prefers-reduced-motion: reduce` 后 `.petal-shape` transition duration 不再为 0.22s；全局动画样式压缩。
- `HealthFlower.test.ts` 验证：4 个花瓣、中心分数、灰色纹理 + “数据不足”文本、无 hover-only 依赖、click 和 Enter 触发事件。

## 3. 发现与限制

- G4 要求均已通过；V3 UI 数据来自真实 `/api/v1/v3/*`；旧 V2 读取型 API 保留不影响。
- 当前无整体分数为 null 的实际数据（四维均有效）；该状态的灰瓣和无假分由组件属性单测覆盖（stress null）。
- 桌面/手机 smoke 由 headless Chrome CDP 脚本执行（`reports/v3/browser_smoke_cdp.mjs`），不是 CI 自动用例；V3.1 建议纳入自动 E2E。
- 数据不足的独立「当前状态」暂无快照时返回 404，UI 会显示错误态（与 V2 类似，列为已知限制）；不影响真实有数据的主流程。
