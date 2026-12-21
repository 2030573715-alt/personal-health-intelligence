# V4.0 Phase 0 前端执行前审计

> 依据：《V4.0 健康系统前端交互整改指导书》（`/Users/a1-6/Downloads/V4.0《健康系统前端交互整改指导书》.md`）
> 审计时间：2026-12-20（Asia/Shanghai）· 基线 commit `2b48968`（V3.2）· 工作区干净
> 边界：**只整改前端表现、交互与性能**；不改 V3.1 评分规则、权重、因子、后端数据结构与数据处理逻辑。
> 门禁说明：指导书要求 Phase 0 完成后暂停待审；用户已指示「每个 P 环节没有阻塞就照常继续执行」，因此本报告交付后直接进入 Phase 1。

## 0. 结论摘要

| 问题 | 结论 |
|---|---|
| 前端是否计算/换算分数 | **否**。前端对 `overall_score` / `dimension.score` / `factor.score` 只做 `toFixed(1)` 显示舍入与颜色映射，无重算、无 0–10↔0–100 换算 |
| 评分核心区 | 全部在 `backend/app/analytics/scoring/`（5 个文件）+ `backend/tests/test_v3_scoring.py` 等；**本次零改动** |
| 四页现状 | Now 已按 V3.2 精简为三层；Trends 24 张卡片**全部是同一种 SVG 迷你折线**；AI 与 Profile 仍有大量英文眉题、过程标签、重复数字与长句 |
| 最大性能问题 | ① 指标详情页把 1.5–1.6s 的 `devices` 端点与图表串在同一个 `Promise.all`（实测核心内容 4.8s）；② ECharts 全量包 1.13MB 只被一个路由使用；③ Element Plus 全量 CSS 374KB 在**每个**页面阻塞渲染，而全项目只有 Profile 页的 1 个组件在用；④ Now 页分数时间由后端冷启动延迟支配（空闲后首次 2.9–3.0s） |
| 圆环现状 | V3.2 圆环角度已按权重、点击抬起/变灰/滚动数字可用；但**没有**左移、旋转、连接线、详情面板、能量条、因子替换；每帧重建 4 条 SVG path（344 个坐标点），不是 transform/opacity 动画 |
| 阻塞项 | 无。3 项需留存的限制见第 9 节（其中「作息热力图无数据源」需后端新增只读端点，超出本次边界） |

## 1. 技术栈与依赖

| 项 | 现状 | 证据 |
|---|---|---|
| 框架 | Vue 3.5.47（`<script setup>` + TypeScript） | `frontend/package.json` |
| 构建 | Vite 8.4.4 + `@vitejs/plugin-vue` 6.1.1；`vite.config.ts` 只有 vue 插件与 `/api` 代理，**无 manualChunks / optimizeDeps** | `frontend/vite.config.ts` |
| 类型/测试 | TypeScript 6.0.3、`vue-tsc` 3.4.1（`type-check`）、Vitest 5.1.2 + jsdom 31 + `@vue/test-utils` 2.6（`test`） | `package.json` |
| 路由 | **手写 hash 路由**，非 vue-router：`parseHash` / `buildHash` / 模块级 `currentHash` ref + `hashchange`（无卸载）/ `useRoute()` computed / `navigate()` | `frontend/src/router.ts:10-54` |
| 状态管理 | **无**。`src/stores/`、`src/router/` 只有 `.gitkeep`；无 pinia / provide / localStorage。唯一跨页共享状态是 `router.ts:34` 的 `currentHash` | grep 全 `src/` 零命中 |
| 图表 | ECharts 6.1.0（**全量包** `import * as echarts from 'echarts'`，仅 `MetricChart.vue` 使用）；`TrendMiniChart.vue` 是手写 SVG 迷你折线；`ScoreDonut.vue` 是手写 SVG 扇环 | `MetricChart.vue:3`、`TrendMiniChart.vue:18` |
| 组件库 | Element Plus 2.14.9：`main.ts:2` 全量引入 CSS（363KB），全项目只有 `HealthStatus.vue:3-10` 用 6 个组件（只在 Profile 页出现） | `main.ts:2`、`HealthStatus.vue` |
| 图标库 | **无**。导航用汉字字形（态/势/AI/档/复/动/律/压），状态用 `!`/`∅`/`☰`/`×`/`←`/`→` 字符，无 emoji | `App.vue:18-21,105,173`、`StatePanel.vue:48` |
| 动画库 | **无**（无 framer-motion / GSAP / Motion One / VueUse Motion）。圆环用自写 rAF 弹簧，数字滚动用 `<Transition>` + CSS | `ScoreDonut.vue:110-134`、`RollingFigure.vue` |
| 样式 | 全局 `src/style.css`（409 行）+ 各 SFC `<style scoped>`；两套并行令牌 `--phi-*` / `--v3-*`，**无圆角/间距/字号令牌** | `style.css:1-23,351-361` |
| 包管理 | pnpm 12.11.2 | `package.json` |

**Bencho 参考代码**：`/Users/a1-6/Downloads/圆环演示.md`，MIT（bencho.dev/licence），依赖 `framer-motion` + React。V3.2 只移植了轮廓算法与弹簧常量（`frontend/src/donutGeometry.ts`），未引入 React/framer-motion，也未做 3D 视图。V4.0 继续按「只借鉴交互与视觉逻辑、用项目现有 Vue 技术栈实现」执行。

## 2. 四个主页面：结构与数据链路

路由在 `App.vue:24-37` 的 if 链里，7 个视图全部 `defineAsyncComponent` 懒加载（`App.vue:6-12`），`<component :is="currentView" :key="route.path">` 放在 `<transition name="page" mode="out-in">` 中（`App.vue:187-195`）。

| 页面 | 路由 | 视图 | 子组件 | 数据来源 |
|---|---|---|---|---|
| Now | `#/dashboard` | `CurrentStatusView.vue`（224 行） | `ScoreDonut`、`StatusPill`、`StatePanel` | `GET /api/v1/v3/dashboard/current-status` |
| Trends | `#/longevity`（`#/trends` 为别名） | `LongevityView.vue`（120 行） | `PageHeading`、`TrendMiniChart`、`StatePanel` | `GET /api/v1/v3/longevity/cards?window=` |
| AI | `#/ai` | `AiView.vue`（805 行） | `InsightDetail`(456 行)、`WindowSwitch`、`StatusPill`、`PageHeading`、`StatePanel` | `GET /api/v1/ai/status`、`/api/v1/metrics`、`/api/v1/insights?limit=20`、`/api/v1/insights/{id}`；用户触发 `POST /api/v1/ai/insights/generate`、`POST /api/v1/ai/chat` |
| Profile | `#/profile` | `ProfileView.vue`（518 行） | `V3RecordSummary`、`HealthStatus`(Element Plus)、`StatusPill`、`PageHeading`、`StatePanel` | `GET /api/v1/metrics`、`/api/v1/imports?limit=100`、`/api/v1/v3/health-record/coverage`、`/api/v1/v3/health-record/devices`、`/api/v1/ai/status`、`/api/v1/system/health`；上传 `POST /api/v1/imports/apple-health` |

二级页面（保留，不作为主入口）：`#/assessment/{recovery|exercise|behavior|stress}` → `DimensionDetailView`；`#/factor/{dim}/{factor}` → `FactorDetailView`；`#/metric/{metric}?window=` → `MetricDetailView`（唯一使用 ECharts 的页面）。

**死代码**（无任何路由/导入引用，构建产物中不存在）：`views/DashboardView.vue`(542)、`views/TrendsView.vue`(480)、`views/DimensionView.vue`(646)，以及只被它们引用的 `components/TrendTag.vue`。

**评分数据链路**：`engine.rebuild_scoring()` 写快照 → `v3_service.build_*` 只读组装（仅做展示聚合：median / difference% / 年度 mean、sum / coverage / 设备分组，**不重算分数**）→ `/api/v1/v3/*` → `frontend/src/api/v3.ts`（纯类型 + fetch，无变换）→ 视图 → `utils/format.ts` 显示格式化。分数、评级、权重字符串全部原样透传。

## 3. 评分 / 数据核心区（本次不得改动）

| 文件 | 作用 |
|---|---|
| `backend/app/analytics/scoring/engine.py`（791 行） | **唯一**计算分数的地方：窗口统计、个人基线（median/IQR/MAD）、睡眠簇、因子评分、维度加权聚合、总分门禁、快照落库 |
| `backend/app/analytics/scoring/rules_v3_0.json`（506 行） | 版本化规则：权重、锚点、最低有效天、评级边界、caveats。`algorithm_version=3.0.0`、`rule_version=factor-rules-3.0.0`、权重 0.4/0.3/0.2/0.1、26 个因子条目 |
| `backend/app/analytics/scoring/config.py` | 规则加载与 `rating_for()`（0–10 → 五档） |
| `backend/app/analytics/scoring/v3_service.py`（461 行） | V3 API 的只读 payload 组装（展示聚合） |
| `backend/app/api/v1/**`、`backend/app/models/**`、`backend/alembic/**` | 路由、数据模型、迁移 |
| `backend/tests/test_scoring_config.py`、`test_v3_scoring.py`、`test_v3_api.py` | 钉住权重和=1、评级边界、缺失≠0、维度按有效因子重归一、总分门禁（≥2 维且有效权重 ≥0.60） |
| `data/phi.db`、原始 Apple Health 导出 | 数据本身 |

前端侧「改了就可能改数字」的文件（本次只允许改呈现，不改数值语义）：`frontend/src/api/*.ts`（传输/类型）、`frontend/src/utils/format.ts`（全部显示格式化）、`frontend/src/utils/labels.ts`、`frontend/src/v3Constants.ts`、`frontend/src/constants.ts`、`frontend/src/donutGeometry.ts`（权重→角度、分数→颜色）。

**当前实测值（整改前基线）**：`GET /api/v1/v3/dashboard/current-status` → 总分 **68.99 一般**，评估日 **2026-12-16**（窗口 2026-11-17 → 2026-12-16），算法 3.0.0 / 规则 factor-rules-3.0.0；恢复 **65.42** 一般（w 0.4）、运动 **81.26** 比较健康（w 0.3，partial）、行为 **62.53** 一般（w 0.2）、压力 **59.39** 一般（w 0.1）。校验：65.42×0.4+81.26×0.3+62.53×0.2+59.39×0.1 = 68.991 ✓。

## 4. 冗余清单（指导书要求删除的项）

### Now（`CurrentStatusView.vue`）
已是四页中最干净的一页：结论句 + 圆环 + 3 张变化卡；无英文眉题、无过程标签、无长句。剩余可议项：`数据截至 {{ evaluation_date }}`（`:80`，10 秒测试需要，保留）；页面标题在 `App.vue` 出现两处不同字符串（顶栏 context `四维评分` + `h2 当前状态`）。

### Trends（`LongevityView.vue`）
- 英文眉题：`V3.0 · LONGEVITY`（`:50`）、`ANNUAL RECOMPUTATION`（`:75`）。
- 过程标签：`{{ group.cards.length }} 个指标`（`:61`）、`核心指标/辅助指标`、`· 稀疏`（`:64`）、`有效 90/90 天（100%）` + `样本 27772 · 最低 45 天`（`:68`）、`日均值 mean`（`:78`，中文标签里夹英文）、`完整年度/不完整年度`（`:78`）、年度表 7 列（`:77`）。
- 同一事实两种写法：覆盖率同时给分数与百分比（`:68`）；数据不足时 pill 与 note 各说一遍（`:64` + `:69`）。
- 长句：`按类别组织的指标卡片墙；每个窗口只展示后端真实计算，稀疏数据不会给出过度确定的结论。`（`:50`）、`数据不足：不给出趋势结论，不补 0。`（`:69`）、`年度值按日历年独立计算；不完整年度与设备切换均已标注。`（`:75`）。
- **图表重复**：24 张卡片全部是同一种 `TrendMiniChart` 折线。

### AI（`AiView.vue` + `InsightDetail.vue`）
- 英文眉题：`V3.0 · AI INSIGHTS & CHAT`（`:217`）、`BACKEND AI STATUS`（`:246`）、`WEEKLY`（`:281`）、`METRIC TREND`（`:295`）、`LATEST ANSWER`（`:373`）、`INSIGHT #{{ id }}`（`InsightDetail.vue:73`）。
- 同一事实多处：AI 可用状态 3–4 处（`:222` pill、`:247` h2、`:258` 能力、`V3RecordSummary.vue:41`）；模型 ID 3 处（`:254`、`:376`、`InsightDetail.vue:88`）；Prompt 版本 3 处（`:262`、`:376`、`InsightDetail.vue:92`）；请求 ID 2 处；洞察 ID 3 处；「不自动调用模型」3 处（`:219`、`:267`、`:283`）；「不是诊断」2 处（`:230` + 页脚）。
- 过程标签：模型 ID、Prompt 版本、Token、耗时、请求 ID、审计 ID、`{{ questionLength }} / 1000`、`共 {{ totalInsights }} 条`、错误码、`失败审计 #…`。
- 长句 13 处（`:219`、`:230`、`:248`、`:267`、`:275`、`:283`、`:297`、`:319`、`:335`、`:360`、`:388`、`:398`、`:441` + `InsightDetail.vue:129,141,170,179,213`）。
- 页面名称三套：`AI 洞察与对话` / `AI 洞察` / `后端 AI 证据`。

### Profile（`ProfileView.vue` + `V3RecordSummary.vue` + `HealthStatus.vue`）
- 英文眉题：`V3.0 · HEALTH RECORD`（`:141`）、`LOCAL HEALTH PROFILE`（`:154`）、`V3.0 SCORE & DATA VALIDITY`（`V3RecordSummary.vue:33`）、`BACKEND STATUS`（`HealthStatus.vue:48`）。
- 重复数字：覆盖率两个口径（`:181` 目录覆盖率 vs `V3RecordSummary.vue:40` 数据充分指标）；上传结果三处（`:122` 消息、`:296` 摘要、`:338` 表格行）；批次总数（`:305` + 行数）；最后导入时间（`:172` + 表格 `:335`）；数据日期范围与最后数据日期（`:164` + `:168`）；硬编码 `24 个指标`（`:191`）；同屏出现 V3.0 / V3.2 / V2.0 四个版本串。
- 过程/实现标签：`按 24 个指标的 daily_metrics 有值天数相加`（`:191`）、`按 metrics.items 的 sample_count 相加`（`:196`）、**把接口路径渲染到界面** `指标可用性与覆盖来自后端 /api/v1/metrics`（`:204`）、`source_hash` 列名（`:281`）、`{{ item.key }}` 原始指标键（`:231`）、服务名/版本/环境/时间戳（`HealthStatus.vue:68-72`）。
- 长句 12 处（`:143`、`:157`、`:186`、`:191`、`:196`、`:204`、`:211`、`:255`、`:281`、`:305`、`:312` + `V3RecordSummary.vue:34,35,45,50,52`）。

### 硬编码样式规模（令牌迁移面）

| 文件 | 颜色 | 圆角 | 阴影 | 间距 | 字号 | 合计 |
|---|---|---|---|---|---|---|
| `App.vue` | 45 | 6 | 4 | 30 | 19 | 104 |
| `CurrentStatusView.vue` | 7（全为 `var()` 兜底） | 0 | 1 | 8 | 5 | 21 |
| `LongevityView.vue` | 29（16 兜底） | 4 | 1 | 19 | 14 | 67 |
| `AiView.vue` | 48 | 6 | 2 | 32 | 21 | 109 |
| `ProfileView.vue` | 20 | 1 | 0 | 17 | 10 | 48 |
| 合计 | 149（其中 **126 为裸值**） | 17 | 8 | 106 | 69 | **349** |

`App.vue`、`AiView.vue`、`ProfileView.vue` **完全不使用 CSS 变量**（纯 hex），因此也不响应 `style.css:378-400` 的深色主题。`style.css` 无圆角/间距/字号令牌，192 处声明需要先建令牌才能机械替换。

## 5. 性能基线（实测）

环境：macOS，headless Chrome（CDP 9222），**Vite dev server** 127.0.0.1:5173，后端 127.0.0.1:8000，同一份数据（评估日 2026-12-16）。脚本：`reports/v4/measure_cdp.mjs`（页面时间线 + 全页截图）、`reports/v4/ring_probe_cdp.mjs`（圆环交互）。原始数据：`reports/v4/evidence/baseline_timing.json`、`baseline_ring.json`。

### 5.1 页面时间线（`performance.now()`，页面内打点；ms）

| 页面 | 视口 | 框架 shell | 核心内容 core | 就绪 ready | API 调用数 | DOM 节点 | 横向溢出 |
|---|---|---|---|---|---|---|---|
| Now | 1440 | 29.9 | **1859.9** | 1859.9 | 1 | 137 | 无 |
| Trends | 1440 | 28.9 | 119.2 | 119.2 | 1 | 605 | 无 |
| AI | 1440 | 25.8 | 60.9 | 60.9 | 4 | 376 | 无 |
| Profile | 1440 | 26.6 | 137.2 | 137.2 | 5 | 641 | 无 |
| 维度详情 | 1440 | 24.7 | 111.7 | 111.8 | 2 | 335 | 无 |
| 指标详情 | 1440 | 23.6 | **4801.9** | 134.7 | 5 | 124 | 无 |
| Now | 390 | 27.4 | 709.4 | 709.4 | 1 | 137 | 无 |
| Trends | 390 | 21.8 | 136.1 | 136.1 | 1 | 605 | 无 |
| AI | 390 | 23.4 | 64.5 | 64.5 | 4 | 376 | 无 |
| Profile | 390 | 21.9 | 134.2 | 134.2 | 5 | 528 | 无 |

异常项与原因：
- **Now 1859.9ms**：唯一耗时是 `/api/v1/v3/dashboard/current-status`（68 → 1848ms）。该端点**冷 2.9–3.0s / 热 0.34–0.52s**，空闲约 45s 后重新变冷（实测 `warm1=2.94 warm2=0.52 warm3=0.34`，`idle45s=3.00`，`next=0.38`）。这是后端侧成本，前端只能做骨架与预取。
- **指标详情 4801.9ms**：`MetricDetailView.vue:39-44` 把 `fetchV3Devices()`（1.46–1.63s，且本次测量中 134 → 4752ms）与其他请求放在同一个 `Promise.all`，图表被最慢的端点拖住。改为延后加载即可降到 ~150ms。

### 5.2 端点耗时（curl，3 次取中位；秒 / 字节）

| 端点 | 中位 | payload |
|---|---|---|
| `/api/v1/v3/dashboard/current-status` | 0.309（冷 2.9–3.0） | 7 747 |
| `/api/v1/v3/longevity/cards?window=90` | 0.051 | 82 589 |
| `/api/v1/v3/health-record/devices` | **1.456**（最差 2.43） | 10 340 |
| `/api/v1/v3/health-record/coverage` | 0.0088 | 7 030 |
| `/api/v1/metrics` | 0.0058 | 11 915 |
| `/api/v1/insights?limit=20&offset=0` | 0.0027 | 8 587 |
| `/api/v1/imports?limit=100&offset=0` | 0.0020 | 7 765 |
| `/api/v1/ai/status` | 0.0012 | 390 |

### 5.3 构建产物（`pnpm build`，2026-12-20）

| 资源 | raw | gzip |
|---|---|---|
| `MetricDetailView-*.js`（含 **全量 ECharts**） | 1 125 238 | 370 465 |
| `index-*.css`（含 **全量 Element Plus CSS**） | 374 266 | 51 686 |
| `index-*.js`（入口） | 92 166 | 36 171 |
| `ProfileView-*.js`（含 Element Plus JS） | 64 529 | 23 943 |
| `AiView-*.js` | 18 701 | 7 058 |
| `CurrentStatusView-*.js` | 9 768 | 4 207 |
| `LongevityView-*.js` | 6 045 | 2 964 |

ECharts 只在 `MetricDetailView` 路由的 chunk 里（四主页面的 chunk 不含 echarts 标记），但 Element Plus CSS 在**每个**路由阻塞渲染。

### 5.4 圆环交互（V3.2 基线）

| 选中 | 稳定耗时 | 帧数 | 几何变化次数 | 平均 fps | 最差帧间隔 | p95 帧间隔 |
|---|---|---|---|---|---|---|
| 恢复 | 696.2ms | 95 | 37 | 58.1 | 33.4ms | 16.8ms |
| 运动 | 689.9ms | 94 | 36 | 57.5 | 33.4ms | 16.8ms |
| 行为 | 668.3ms | 94 | 35 | 57.5 | 33.4ms | 16.8ms |
| 压力 | 692.6ms | 93 | 34 | 56.9 | 33.4ms | 33.3ms |

连续点击（110ms 间隔，3 个扇区）：最终停在最后一个点击的扇区 ✓，稳定 948.1ms，无状态错乱。

**已发现的交互缺陷**：压力扇区（10%，最窄）抬起后，再点击它**原来所在的位置**会选中相邻的行为扇区——被抬起的扇区连同原 path 一起外移 12px，原位置露出邻居。V4.0 的「点击区域应比可见路径略宽」与「点击空白复位」正是为这类问题设置。

> **Phase 4 实测更正（2026-12-21）**：按浏览器真实命中逐点核对，该缺陷**未复现**——V3.2 与 V4.0 在静止与四个选中态下，可见带上每个采样点的命中目标都属于该扇区自身（0 抢占、0 未覆盖），选中后点击原位置只会复位或无操作，从不选中邻居。原因是被抬起的扇区在原位仍留有同形状的 `.donut-cap` 覆盖。方法与证据见 `docs/V4.0/phase4_ring.md` §4.4b 与 `reports/v4/hitcover_cdp.mjs`。本段原文保留以存 Phase 0 当时的事实。

### 5.5 圆环每帧成本（静态分析）

`ScoreDonut.vue` 的 rAF 循环（`:110-134`）每帧：16 次弹簧积分（4 组 × 4 扇区，各 2 个半步）→ 1 次 `frame.value += 1` → `slices` computed 重算 4 个扇区，每个重建整条轮廓并序列化 `d`（合计 344 个坐标点、344 次 `toFixed(2)`）→ 4–5 个 `<path :d>` 写入 → SVG 重新光栅化。动画属性包含 `d`（几何）与 `--c`（颜色），不是 transform/opacity。全项目 `will-change` 零使用。

## 6. 已知性能问题列表

| # | 问题 | 位置 | 影响 | V4.0 处理 |
|---|---|---|---|---|
| P1 | `devices`（1.5s）与图表串行等待 | `MetricDetailView.vue:39-44` | 指标详情核心内容 4.8s | 延后加载 devices，图表先出 |
| P2 | ECharts 全量包 | `MetricChart.vue:3` | 1.13MB / 370KB gz 单 chunk | 改 `echarts/core` 按需注册 |
| P3 | Element Plus 全量 CSS 全局阻塞 | `main.ts:2` | 每页 374KB raw / 52KB gz CSS | 用原生标记替换 `HealthStatus` 的 6 个 EP 组件，移除依赖 |
| P4 | Now 分数时间受后端冷启动支配 | `/api/v1/v3/dashboard/current-status` | 冷 2.9–3.0s | 分层加载（框架 → 骨架 → 数据），导航意图预取；不改后端 |
| P5 | 圆环每帧重建 path | `ScoreDonut.vue:139-160` | SVG 重光栅化，非合成层动画 | 静态 path + CSS transform/opacity |
| P6 | 数字滚动用 `filter: blur` | `RollingFigure.vue:73-101` | 滤镜是绘制属性 | 去掉 blur，只留 translate/opacity |
| P7 | 每次路由变化整页重挂载并重新请求 | `App.vue:187-195`（`:key="route.path"`） | 无缓存、无共享 | 页面内缓存 + 稳定 key；跨页不重复请求同一端点 |
| P8 | AI 状态被两个页面各自请求 | `AiView.vue:123` + `V3RecordSummary.vue:23` | 重复请求 | 轻量请求去重（按 key 合并 in-flight） |
| P9 | Trends 24 个 SVG 折线同时渲染 | `LongevityView.vue:67` | 605 节点；类型单一 | 图表类型按语义分配；重图表只在需要 tooltip/区间带/堆叠处使用 |
| P10 | `MetricChart` 深度 watch 全量 `setOption(true)` | `MetricChart.vue:117,133-137` | 每次 props 变化整体重绘 | 改浅比较 + `notMerge:false` 局部更新 |

## 7. 圆环技术方案（Phase 4）

**结论：保留手写 SVG，重写为「静态几何 + CSS transform/opacity」，不再每帧重建 path。**

| 组件 | 职责 | 实现要点 |
|---|---|---|
| `HealthOverview` | 页面容器：圆环区 + 详情面板 + 下方因子区 | 桌面左右布局，移动端纵向；管理选中维度与维度详情懒加载 |
| `WeightedHealthRing` | 四扇区绘制、整体平移与旋转 | 角度 = `weight × 360°`（`spansFor`），扇区颜色 = **维度色令牌**（不是分数）；整个 `<svg>` 元素做 `transform: translateX() rotate()`，`transform-origin` 为圆心，过渡 620ms `cubic-bezier(.2,.85,.25,1.12)` |
| `RingSegment` | 单扇区 path、hover、点击、可访问性 | 可见 path + 更宽的透明命中 path；`role="button"`、`aria-pressed`、名称/权重/分数 |
| `RingCenterScore` | 总分 ↔ 维度分 | HTML 覆盖层（不随 SVG 旋转），`RollingFigure` 逐位滚动，去掉 blur |
| `RingConnector` | 选中扇区外缘 → 面板左缘 | 独立覆盖 SVG，按 DOM 实测锚点绘制三次贝塞尔；`opacity` + `stroke-dashoffset` 入场，主题色低透明度 + 末端小圆点 |
| `DimensionDetailPanel` | 维度名、主分数、能量条、2–3 个关键因子 | 渐入用 opacity/translate；数据不足时明确提示，不给假分 |
| `EnergyBar` | 分数充能 | 轨道 + `transform: scaleX(score/100)`，`transform-origin: left center` |
| `DimensionFactors` | 维度因子 | 首次选中时懒加载 `GET /api/v1/v3/assessments/{dim}`，按权重取前 2–3 个参与评分的因子；切换维度连续过渡不整体复位 |

- **旋转目标角**：目标方向 = 3 点钟（SVG 坐标系 0°），旋转量 = `0 − 扇区中心角`，由 `spansFor` 的中位角自动计算，不写死四个角度。方向以实测为准（SVG `rotate` 顺时针为正）。
- **权重与分数严格区分**：角度只读 `dimension.weight`；分数只出现在环心、面板、能量条与因子卡。
- **复位**：再次点击当前扇区 / 点击圆环空白 / 面板上的返回按钮 → 平移与旋转回零、连接线渐出、面板渐出、能量条收回、环心恢复总分、下方恢复总览。
- **连续切换**：只更新选中扇区、连接线锚点、环心数字、面板与因子；用单一选中状态 + 过渡，不堆叠定时器。
- **reduced-motion**：关闭弹性与滚动，直接呈现终态。
- **颜色**：`--color-recovery #4D8DDB`、`--color-activity #E99A43`、`--color-behavior #36A77A`、`--color-mental #9276D8`，四页一致。

## 8. Trends 图表方案（Phase 5）

**结论：不引入第二套图表引擎。** 卡片用按语义扩展的手写 SVG（现有 `TrendMiniChart` 思路），只有需要 tooltip / 区间带 / 堆叠 / 雷达的「重点卡」用 ECharts（按需注册，实例 ≤ 8，卸载时 dispose）。

| 数据类型 | 指标 | 图表 | 语义与约束 |
|---|---|---|---|
| 睡眠 | sleep_core / deep / rem / awake（按日期连接） | 堆叠柱状 | 只堆叠真实存在的日期，缺失日留空不补 0；图例标明类别 |
| 心率 | heart_rate、resting_heart_rate、respiratory_rate | 平滑折线 + 基线区间带 | `smooth` 仅视觉插值；tooltip 显示真实采样值；区间带上下界来自 `/api/v1/metrics/{m}/baselines`（P25–P75），不构造 |
| 日常活动 | steps、active_energy、stand_hours | 柱状 | 离散日值 |
| HRV | hrv_sdnn | 点阵（scatter） | 不连线 |
| 血氧 | oxygen_saturation | 点阵 | 稀疏测量不插值 |
| 运动 | exercise_time | 柱状 | workout_* 无数据 → 空状态 |
| 环境 | environmental_audio、headphone_audio | 面积折线 | 仅连续序列 |
| 四维综合 | 四个维度 | 雷达 | 统一 0–100 量尺，不自动缩放；数据来自 `/api/v1/v3/assessments/overview` |
| 作息 | — | **无数据源** | 见第 9 节 R2 |

主题色按指导书 7.2（睡眠蓝、心率红、活动橙、HRV 紫、血氧青、运动绿、环境灰蓝）；背景统一白色，颜色只出现在线条/柱体/点/图标。

## 9. 留存问题（不阻塞 Phase 1，需知会）

| # | 问题 | 影响 | 处理 |
|---|---|---|---|
| R1 | 《PHI 健康系统 V4.0 修缮整改报告-2026-12-20》未提供（Downloads 与仓库内均无） | 审计只能依据指导书 + 代码，无法核对报告中的原始问题编号 | 若提供可补充对照 |
| R2 | **作息热力图无前端数据源**：`sleep_regularity` 因子的日序列只在 `engine._sleep_schedule()` 内部使用，没有任何 API 暴露；`/api/v1/metrics` 的 24 个指标中也没有作息项 | 指导书 7.2 的「作息 → 热力图」无法实现 | 按指导书「不得生成虚构图表」显示空状态并说明；实现需后端新增只读端点，超出本次边界 |
| R3 | Now 页分数时间受后端冷启动支配（冷 2.9–3.0s） | 首屏「核心分数显示时间」无法在前端侧根治 | 分层加载 + 预取；后端优化留作独立问题 |
| R4 | `devices` 端点 1.5–1.6s（`health_samples` GROUP BY） | 指标详情页被拖慢 | 前端延后加载；后端优化留作独立问题 |
| R5 | V3-KI-09：V3 AI weekly live 502 未验证 | AI 页「最新洞察」只能基于历史成功记录（#11）展示 | 延续 V3 已知问题 |
| R6 | 指导书要求 Phase 0/4/8 暂停待确认 | — | 用户已指示无阻塞即继续，记录为门禁覆盖 |

## 10. 各阶段预计修改文件

| Phase | 计划修改/新增 | 是否触及评分/数据/接口 |
|---|---|---|
| 1 设计令牌 | 新增 `src/styles/tokens.css`；重写 `src/style.css`；四页 + 组件 `<style>` 迁移到令牌；取消深色主题 | 否 |
| 2 侧边栏 | `src/App.vue`（导航、顶栏、移动端底部导航）；新增 `lucide-vue-next` 依赖 | 否 |
| 3 页面收敛 | `src/App.vue`（路由：维度入口移除、旧路由重定向到 Now 并自动选中）；删除死视图 3 个 + `TrendTag.vue`；检查所有内部链接与空状态 | 否 |
| 4 Now 圆环 | 新增 `components/health/*`（HealthOverview / WeightedHealthRing / RingSegment / RingCenterScore / RingConnector / DimensionDetailPanel / EnergyBar / DimensionFactors / OverviewSummary）；重写 `CurrentStatusView.vue`；删除 `ScoreDonut.vue` 及其测试；`donutGeometry.ts` 保留角度/轮廓，移除弹簧 | 否（只读 `current-status` + `assessments/{dim}`） |
| 5 Trends | 重写 `LongevityView.vue`；新增图表组件（堆叠柱 / 平滑折线+带 / 柱 / 点阵 / 面积 / 雷达）；`MetricChart.vue` 改按需注册；`TrendMiniChart.vue` 扩展或替换 | 否 |
| 6A AI | 重写 `AiView.vue`；重构 `InsightDetail.vue`（审计细节收进二级区域） | 否（不新增/不篡改 AI 内容） |
| 6B Profile | 重写 `ProfileView.vue`、`V3RecordSummary.vue`、`HealthStatus.vue`（去 Element Plus） | 否 |
| 7 性能 | `main.ts`（移除 EP CSS）、`MetricDetailView.vue`（延后 devices）、`MetricChart.vue`（按需注册 + 浅比较）、请求去重、圆环动画改造、测量脚本复跑 | 否 |
| 8 回归交付 | `docs/V4.0/implementation_report.md`、`visual_regression.md`、`performance_report.md`、`score_regression_report.md`；截图目录；`docs/known-issues.md` | 否 |

## 11. 兼容性与风险

| 风险 | 评估 | 缓解 |
|---|---|---|
| 旋转方向 / `transform-origin` 在 SVG 上的跨浏览器差异 | 中 | 用整块 `<svg>` 元素的 CSS transform（HTML 层，合成层），不以 SVG 子元素为变换对象；桌面 + 移动实测 |
| 连接线锚点随布局变化 | 中 | 锚点用 `getBoundingClientRect` 实测 + `ResizeObserver`，不写死坐标 |
| ECharts 按需注册后功能缺失 | 低 | 明确注册 Line/Bar/Scatter/Radar + Grid/Tooltip/MarkLine/MarkArea/Legend；构建后跑 smoke |
| 移除 Element Plus 影响 `HealthStatus` | 低 | 用原生标记重写该组件（只有 6 个组件、1 个页面） |
| 取消深色主题 | 低 | 指导书 3.1 明确「不做深色大面积背景、页面底色纯白」；同步更新 V3.2 smoke 中的暗色断言 |
| 旧书签 `/assessment/*` | 低 | 重定向到 `#/dashboard?dimension=<key>` 并自动选中 |
| 新增依赖 `lucide-vue-next` | 低 | ISC 许可、零依赖、peer 仅 vue；按图标 tree-shake |
| 后端冷启动导致 Now 首屏数字晚到 | 高（体验） | 骨架占位（不显示假分数）+ 导航意图预取；不在前端缓存旧分数冒充当前值 |

## 12. Phase 0 交付物

- 本报告：`docs/V4.0/frontend_audit.md`
- V3.1 基线截图：`docs/V4.0/screenshots/baseline/`（now / trends / ai / profile × desktop 1440 + mobile 390，另有 dimension、metric 桌面）
- 测量脚本：`reports/v4/measure_cdp.mjs`、`reports/v4/ring_probe_cdp.mjs`
- 基线数据：`reports/v4/evidence/baseline_timing.json`、`reports/v4/evidence/baseline_ring.json`
