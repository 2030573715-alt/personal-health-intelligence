# Phase 7 质量报告：Web 前端

- 日期：2026-12-17
- 阶段：Phase 7（Web 前端）
- 范围：仅 `frontend/`（以及 README/docs/reports）；后端 API、数据库 schema、AI 数据均未修改。
- 前置决定：用户确认将 Phase 6 的未解决问题保留到后续测试窗口，不阻塞 P7；见 [docs/known-issues.md](../../docs/known-issues.md)。
- 当前状态：**功能实现完成，G7 自检通过；未进入 Phase 8。**

## 1. 交付范围

- 整体导航：桌面固定侧栏、手机抽屉/遮罩/滚动锁、404 页面、hash 深链与 query。
- Dashboard：真实 overview 总体状态、summary、数据期间、最后导入、数据质量覆盖率、重点变化、五维入口。
- 五个专项评估页：heart / sleep / fitness / activity / vitality；维度 summary、成员指标、单指标真实 series/trend 图表、数据不足与 partial 警示。
- 长期趋势：24 指标选择、7/30/90/365 切换、真实 ECharts 折线（日值/参考中位数/基线中心）、周期统计与 caveats。
- AI 洞察与对话：AI status/privacy、手动生成周报/指标解读、自然语言问答、success/failed 历史、模型错误、工具调用与 E 证据、usage/validation、完整审计 JSON。
- 健康档案与导入：指标档案表、最后数据日期/最后导入时间、导入历史、Apple Health ZIP/XML FormData 上传（真实接口）与错误/批次提示。
- loading / empty / error / no-permission 状态；真实 API 请求；无 mock 成功数据。
- 自动化测试与 headless Chrome 真实浏览器 smoke；截图/脚本/文本证据。

## 2. 实际验证结果

| 检查 | 结果 | 证据 |
|---|---|---|
| 前端 Vitest | **29 passed**（8 个文件；Phase 7 新增 24 条） | `frontend_test.txt` |
| `pnpm type-check` | 通过 | `frontend_typecheck.txt` |
| `pnpm build` | 通过；视图 lazy，初始 app chunk ~89 kB，ECharts 独立 chunk；>500 kB 提示仅性能警告 | `frontend_build.txt` |
| 后端回归 | **131 passed**（1 个既有 Starlette httpx warning） | `backend_pytest.txt` |
| `alembic check` | No new upgrade operations | `alembic_check.txt` |
| browser smoke（desktop 1440） | Dashboard、Trends、Heart、Sleep、Fitness、Profile、AI、404 正常，无异常 | `ui_smoke.txt` |
| browser smoke（mobile 390） | 九个主要路由 `scrollWidth == innerWidth`，无横向溢出；抽屉可开关；AI 顶部/内容加载正常 | `ui_smoke.txt` |
| runtime exceptions / console errors | 空数组 | `ui_smoke.txt` 末尾 |
| window 切换 | Dashboard 点击 7 天 → URL `window=7` 且真实内容变 7 天；Heart 维 7 天 → 数据期间变化 | `ui_smoke.txt` |
| metric 切换 | Trends 的 select → vo2max，URL 更新；无 canvas、显示数据不足/未绘图 | `ui_smoke.txt` |
| 数据真实 | Heart trend canvas 存在；Heart 专项 HRV 图表；Sleep 专项成员图；vo2max 不足时无图；数字来自真实 API | `ui_smoke.txt` + 截图 |
| AI 失败页 | 选择失败的 #10 历史：显示 `ai_model_busy`、Provider 1305、无回答、有证据/审计 | `ui_smoke.txt` + `ai-failed-history-desktop.png` |
| AI 页面加载不触发模型 | `health_insights` 测试前后均为 10 行 | smoke 运行前后 DB 计数 |
| UI states | 403 → 无权访问；空历史 → “还没有 AI 洞察/选择一条洞察”；loading spinner；恢复后真实 coverage 显示 | `ui_state_smoke.txt` |
| 静态假数据/密钥扫描 | runtime source 未发现静态健康数值；frontend 无 `ZHIPU_API_KEY`/测试 key | 见下 |
| 依赖 | 无新增依赖（复用已安装 Vue/TypeScript/Vite/ECharts/Element Plus）；移除不必要的 Element Plus 全局插件注册 | package.json / main.ts |

### 2.1 Browser smoke 具体覆盖

- 桌面 1440x1100：Dashboard → window switch → Trends heart 30 → 改 vo2max → Heart → Heart 7d → Sleep partial → Fitness → Profile → AI → AI failed #10 → 404。
- 手机 390x844：Dashboard、Trends、Heart、Sleep、Fitness、Activity、Vitality、AI、Profile 全部加载；移动抽屉打开/关闭；打开后切到 Sleep；无横向溢出。
- 每个路由等待真实 API 返回，确认 loading 已结束；检查 canvas、数据不足文案、成员卡片数量、表格/历史数量。
- `ui_state_smoke_cdp.mjs` 通过 `Page.addScriptToEvaluateOnNewDocument` 模拟 API 403、空 AI 历史、pending overview；未修改数据库，随后恢复正常页面。

### 2.2 无静态假数据/密钥扫描

```bash
grep -RInE '75\\.37|1,950,277|heart_rate.*: *7[0-9]' frontend/src --include='*.ts' --include='*.vue' | grep -v '\\.test\\.' | head
grep -RInE 'ZHIPU_API_KEY|zhipu_api_key|unit-test-key|sk-[A-Za-z0-9]' frontend/src frontend/.env.example
```

两项均无输出。测试 fixture 只在 `*.test.ts`；生产 runtime 没有健康数值、AI key 或模拟成功数据。数据只从真实 API 获取。

## 3. G7 闸门逐项

| G7 检查 | 结果 | 证据 |
|---|---|---|
| 所有主要页面可正常访问 | 通过 | 桌面/手机 smoke 全路由；404；抽屉导航；no console errors |
| 图表使用真实后端数据 | 通过 | ECharts 输入来自 `/metrics/{metric}/series` points；参考/基线来自 `/trend`；无静态图表数据 |
| 时间范围切换有效 | 通过 | Dashboard 7d 点击后 URL 与 summary/内容变化；Heart 7d 期间变化；Trends 支持 7/30/90/365 |
| 单位、时间、趋势标签一致 | 通过 | 共享 `unitLabel`/`trendLabel`/`formatDateTime`（naive UTC → 本地）；选项/图表/统计卡片统一；截图验证 |
| 数据不足时不显示误导性图表或结论 | 通过 | vo2max 30d 有效5/30 最低20 → 无 canvas、隐藏周期比较、明确警示；Sleep partial 隐藏维度汇总图只展示成员；无补零 |
| 手机与桌面布局可用 | 通过 | 1440/390 的 `scrollWidth == innerWidth`；390 抽屉/遮罩/滚动锁；截图证据 |
| AI 页面展示模型错误和数据依据 | 通过 | #10 失败详情展示 code/provider/request; 成功详情展示 model/prompt/usage/validation/tool_calls/evidence/citations/data_gaps；生成/问答错误有 code/fallback/audit id |
| 不存在仅靠静态假数据冒充页面 | 通过 | 扫描无生产静态健康数值；所有视图使用 API；空/错误/加载状态不伪装成功 |

## 4. 已知限制（不阻塞 G7）

- **未在 P7 重新测试 P6 真实模型**：按用户要求，P6 遗留（weekly/health_qa live provider 1305、措辞残留、prompt 版本等）留在 `docs/known-issues.md`。AI 页面不自动调模型，smoke 前后 `health_insights` 均 10 行。
- 未实际上传真实 Apple Health 文件到上传接口（避免改变正式数据）；FormData 上传函数与 `apiUpload` 有单测，后端导入接口已有既有测试；浏览器 smoke 未触发真实上传。
- browser smoke 不是 `pnpm test` 的自动化用例，而是通过 `reports/phase-07/ui_smoke_cdp.mjs`/`ui_state_smoke_cdp.mjs` 在已启动 Vite + headless Chrome CDP 下手动运行；需要环境有 Chrome。
- 无登录/权限系统；no-permission UI 通过 API 401/403 状态验证（CDP 拦截 403 + 单测），未实现真实 auth。
- 构建仍有 ECharts chunk >500kB 的警告（`MetricChart` ~1.1MB）；已把视图/图表拆 chunk，未进一步做 ECharts 细粒度按需引入。
- ECharts 仅支持图表依赖已安装的完整包；未新增依赖；无 SSR；hash 路由非 URL path。
- P6 遗留失败审计 8 条仍在 `health_insights`（2 success），属于审计历史，不删除。
- 当前 Python 后端 131 条回归与前端 29 条测试通过；没有数据库 schema 或数据迁移改动。

## 5. 证据文件

- `reports/phase-07/frontend_test.txt`、`frontend_typecheck.txt`、`frontend_build.txt`
- `reports/phase-07/backend_pytest.txt`、`alembic_check.txt`、`compileall.txt`
- `reports/phase-07/ui_smoke.txt`（含 desktop activity/vitality 追加）、`ui_state_smoke.txt`、`ui_smoke_cdp.mjs`、`ui_smoke_desktop_extra_cdp.mjs`、`ui_state_smoke_cdp.mjs`
- `reports/phase-07/screenshots/`（Dashboard 1440/390、抽屉、五个维度中重点页、Trends sufficient/insufficient、AI 成功/失败、Profile、404、permission/empty 等）
- `docs/architecture/phase-7-web.md`、`docs/decisions/0007-phase-7-ui.md`
- `docs/known-issues.md`（P6 遗留，不阻塞 P7）
