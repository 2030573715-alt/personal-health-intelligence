# V3.2 前端修改自审核报告

## 1. 本次目标

- 计划目标：按《健康系统 V3.2 前端修改意见》与 Bencho "Budget donut"（MIT）演示，改首页的呈现与交互：删次级标签、花瓣改圆环、圆环可点、数字滚动、入场动画、页面切换平滑。**积分规则与后端数据不变**。
- 实际完成：首页改为三层（结论句 / 四维评分圆环 / 2–3 条变化）；新增 `ScoreDonut.vue` + `RollingFigure.vue` + `donutGeometry.ts`，删除 `HealthFlower.vue` 及其测试；页脚免责缩为一行；页面切换加淡入。评分引擎、规则、权重、数据库与 API 均未改动。

## 2. 变更文件

| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `frontend/src/donutGeometry.ts` | 圆环几何：按权重分配角度、圆角扇区轮廓、弹簧积分、分数→颜色 | 新增 |
| `frontend/src/donutGeometry.test.ts` | 几何单测 6 条 | 新增 |
| `frontend/src/components/ScoreDonut.vue` | 四维圆环组件：SVG 扇区、单 rAF 弹簧、抬起/变灰、入场落环、环下标签、reduced-motion | 新增 |
| `frontend/src/components/ScoreDonut.test.ts` | 组件单测 5 条 | 新增 |
| `frontend/src/components/RollingFigure.vue` | 逐位滚动的数字（`<Transition>` + CSS） | 新增 |
| `frontend/src/components/HealthFlower.vue` / `.test.ts` | 四瓣花，被圆环取代 | 删除 |
| `frontend/src/views/CurrentStatusView.vue` | 三层首页重写 | 修改 |
| `frontend/src/App.vue` | 页面切换过渡、页脚一行免责、版本标识 V3.2、导航描述 | 修改 |
| `reports/v3/browser_smoke_cdp.mjs` | 首页断言改为圆环/三层结构，新增真实指针与悬停检查 | 修改 |
| `README.md`、`docs/user-guide.md`、`docs/v3/FACTOR_DATA_DICTIONARY.md` | 四瓣花描述改为圆环；V3.2 首页说明 | 修改 |
| `reports/v3/PROGRESS.md`、`docs/known-issues.md` | 进度与已知问题 | 修改 |
| `reports/v3/evidence/*`、`reports/v3/screenshots/*` | 本轮测试/构建/smoke 证据与截图 | 修改/新增 |

## 3. 实际执行命令

```bash
cd personal-health-intelligence/frontend
pnpm test            # 40 passed (10 files)
pnpm type-check      # vue-tsc --noEmit，无输出
pnpm build           # built in ~550ms（MetricDetailView chunk 警告延续）

cd ../backend
.venv/bin/python -m pytest -p no:warnings     # 144 passed

cd ..
node reports/v3/browser_smoke_cdp.mjs         # 53 PASS / 0 FAIL / 0 exception / 0 console error
```

## 4. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| backend pytest | **144 passed**（未改后端，回归确认） | `reports/v3/evidence/backend_pytest.txt` |
| frontend Vitest | **40 passed**（10 files；新增 donut 11 条，删除花瓣 2 条） | `reports/v3/evidence/frontend_test.txt` |
| type-check / build | 通过 / 通过 | `reports/v3/evidence/frontend_typecheck.txt`、`frontend_build.txt` |
| 浏览器 smoke | **53 PASS / 0 FAIL**；0 exception、0 console error | `reports/v3/evidence/browser_smoke.txt` |
| 截图 | 首页默认 / 选中 / 移动 / 移动选中 / 暗色；其余页面重拍 | `reports/v3/screenshots/` |

## 5. 验收标准逐项

### 原则一：只留三层，删次级标签

- [x] 首页只有：结论句、四维圆环、3 张变化卡片。
- [x] 删除：标题下「69.0 一般」胶囊、「4/4 个维度有效」、「数据覆盖 99%」、大段免责声明、英文眉题（`V3.0 · CURRENT STATUS`、`WHAT CHANGED · 90 天视角`、`DATA & METHOD`）、卡片内解释长句（`why`）、数据说明面板、PageHeading 的说明段。
- [x] 每个数字只出现一次：总分只在环心；各维度分数只在环下标签；选中某维度后其标签交出分数，环心显示该维度分。
- [x] 评级只在结论句出现一次；环心默认不重复评级（smoke 断言 `home: the rating is not repeated inside the ring`）。
- [x] 免责声明只留页脚一行（smoke 断言页脚仅 1 个 `span` 且含「不提供医疗诊断」）。
- [x] 数据截至日期保留在圆环卡片内（10 秒测试需要）。

### 原则二：花瓣 → 圆环

- [x] 四个扇区围成一环，环心为总分；角度 = 权重占比（实测中位角 72°/198°/288°/342°，外弧 = 144°/108°/72°/36° 减去圆角）。
- [x] 颜色 = 分数：红→黄→绿按维度分取值，无图例文字；环下四个「维度名 + 分数」标签可点。
- [x] 点击扇区：向外抬起（lift 弹簧 ζ≈0.61，略过冲后回稳），其余扇区变灰退后，环心数字逐位滚动为该维度分 + 评级；再点或点环心恢复总分。
- [x] 数字滚动：逐位、30ms 错峰、0.45s 过冲缓动；不是生硬跳变。
- [x] 入场动画：扇区依次落入成环（120ms + i×90ms）；页面切换有 220ms 淡入。
- [x] 3D 视图未做（可选加分项），优先保证 Flat；未引入切换开关。
- [x] 技术：移植实现逻辑而非框架——SVG 扇区路径、单 rAF 弹簧积分、抬起/变灰/数字滚动用 Vue + `requestAnimationFrame` + CSS 复刻；未安装 framer-motion。
- [x] 设计令牌映射到现有变量（`--phi-ink`、`--phi-surface`、`--phi-blue`），未新建全局 CSS 变量；液态玻璃保留（`.glass-card`）。
- [x] `prefers-reduced-motion`：弹簧与滚动关闭，直接呈现终态（单测与 smoke 均验证）。
- [x] 数据不足维度：灰色虚线扇区，环心显示「数据不足」，不给假分（单测验证；当前真实数据四维均有分）。

### 验收 4 条

| # | 标准 | 结果 | 依据 |
|---|---|---|---|
| 1 | 首页 10 秒测试：总分、评级、最差维度、数据截至 | ✅ | smoke `home: 10-second read…`（最差维度由环下标签得出为压力；日期与标签都在首屏内） |
| 2 | 扇区角度与权重一致；点击显示维度分与评级，再点恢复；回弹不卡顿 | ✅ | smoke `slice angles follow the weights 40/30/20/10`、`picked slice…`、`picked again…`；单测 `lets a lifted slice go a touch past its mark and settle on it` |
| 3 | 首页无重复分数、无过程标签、无解释长句；免责仅页脚一行 | ✅ | smoke `no process labels, no long explanation, one disclaimer line`、`the overall score is shown once` |
| 4 | 积分规则与后端数据不变，分数与 V3.1 一致 | ✅ | 后端未改动；API 仍返回 68.99 / 65.42 / 81.26 / 62.53 / 59.39，评估日 2026-12-16；144 backend tests 通过 |

## 6. 实现要点

- **角度即权重**：角度来自 API 的 `V3Dimension.weight`，不是分数；前端不做任何换算。
- **弹簧**：lift（抬起）、hov（悬停微胀）、dim（其余退后）、drop（入场下落）四组弹簧在同一个 `requestAnimationFrame` 循环里积分，只在有运动时运行；帧步长钳到 1/30s，避免后台标签页回来时过冲。
- **抬起扇区画两遍**：原路径留在文档原位（保住焦点、Tab 顺序与点击目标），另在环上叠一份覆盖邻居。若直接重排 SVG 路径，指针下的元素会移动，点击可能落到别的扇区上。
- **数字是真实文本**：环心数字可复制、可被读屏读取；读屏标签随选中维度更新。
- **数字可复制**：`RollingFigure` 的滚轮用 `inline-block` 而非 flex，避免复制/查找时每位数字单独成行。

## 7. 未解决问题 / 已知限制

- 3D 视图未实现（本次为可选加分项）。
- 圆环只支持四个维度（V3 固定四维）；权重和不为 1 时按比例归一。
- 浏览器 smoke 仍是手动 CDP 脚本，未进 CI（延续 V3-KI-10）。
- `MetricDetailView` chunk 1.125MB 警告未变（延续 V3-KI-10）。
- 圆环入场动画依赖 `IntersectionObserver`；不支持时直接呈现终态。
- 真实数据当前四维均有分，「数据不足」灰色虚线扇区只有单测覆盖，未在真实页面上出现。

## 8. 方向一致性

- 评分规则、权重、数据库、API 未改动；前端只改呈现与交互。
- 无虚构数据：分数全部来自 `/api/v1/v3/dashboard/current-status`。
- 未引入新依赖；未新建全局 CSS 变量；未修改原始 Apple Health 数据；`.env` 未动、未提交。
