# V3.0 Phase 06 自审核报告

## 1. 本阶段目标
- 计划目标：按类别组织长期趋势卡片墙；7/30/90/365/全部历史切换；当前值、对比值、趋势说明、迷你图、覆盖率/样本量；跨年复算；设备/不完整年度标注；点击进入指标详情；不把长期趋势做回无分组的单列指标目录。
- 实际完成：新增 `/api/v1/v3/longevity/cards`（分组 + 24 指标 + 各窗口 + sparkline + 年度复算 + 年度 notes/device note）与 `LongevityView.vue`；6 个类别（心率与恢复/睡眠/日常活动/运动与体能/环境暴露/其他）；5 个窗口 tab（含全部历史）；卡片可点击进 `/metric/{metric}`；年度表 12 行显示不完整年度标签；浏览器 smoke 通过（24 卡、6 组、窗口切换、移动端）。

## 2. 变更文件
| 文件 | 变更内容 | 新增/修改/删除 |
|---|---|---|
| `backend/app/analytics/scoring/v3_service.py` | `build_longevity` 分组卡片、sparkline、覆盖率、sample_count、年度复算；`build_highlights` 等 | 新增/修改（Phase2 起同一文件） |
| `backend/app/api/v1/v3.py` | `/longevity/cards`、`/insights/highlights` | 新增 |
| `frontend/src/views/LongevityView.vue`, `components/TrendMiniChart.vue` | 卡片墙、分组、minichart、年度表 | 新增 |
| `frontend/src/api/v3.ts`, `v3Constants.ts` | `V3Longevity` 类型、窗口映射 | 修改 |
| `frontend/src/App.vue` | `/longevity`（并兼容 `/trends`）路由；导航入口 | 修改 |
| `reports/v3/phase-06/self_review.md` | 本报告 | 新增 |

## 3. 实际执行命令
```bash
# 后端/前端验证
cd backend && .venv/bin/pytest       # 144 passed（Phase7 最终同）
cd ../frontend && pnpm test && pnpm type-check && pnpm build
# 浏览器：dashboard→longevity，90→365→全部历史，mobile 390
node reports/v3/browser_smoke_cdp.mjs
# 年度独立复算
backend/.venv/bin/python reports/v3/phase-03/annual_trends_audit.py
```

## 4. 测试结果
| 测试项 | 结果 | 证据/日志 |
|---|---|---|
| 分组 | 6 组：心率与恢复 6 / 睡眠 6 / 日常活动 4 / 运动与体能 5 / 环境暴露 2 / 其他 1 = **24 卡** | browser smoke / `/v3/longevity/cards` |
| 窗口 | 7/30/90/365/all 五个 tab；90→365、all 切换后 URL 与卡片数据更新 | smoke `longevity window ...` |
| 数据一致性 | 卡片 current/reference 来自 `health_assessments` 同 window 证据；sparkline 来自当前窗口 `evidence.current.values`；all 窗口从 DB daily 值重算；无硬编码 | `v3_service.build_longevity` |
| 稀疏 | 每卡有 minimum_valid_days、valid_days、coverage、sample_count；不足显示“数据不足，不给出趋势结论，不补 0”；sparse 标注 | UI/API |
| 跨年复算 | annual table 12 行：workout 50/11/4；VO2Max mean 49.07/44.60/40.14；RHR 61.18/63.99/64.28；HRV 45.54/43.42/42.49；2024/2026 标不完整年度 | `annual_trends_audit_results.json`、UI 年度表 |
| 设备 | 年度 notes/device note 显示 S5/S11 合并、腕温 S11 起始；卡片 API 有 period 起止 | API/UI |
| 手机 | 390 无横向溢出；卡片 1 列；smoke 通过 | `browser_smoke.txt` |
| 点击 | 卡片 role=button/Enter/Space/点击 → `/metric/{metric}?window=...` | UI 代码/smoke |
| 测试 | frontend 31 passed；backend 144 passed；type-check/build 通过 | evidence logs |

## 5. Gate 逐项检查
- [x] 指标按类别组织：6 个有语义的组，非单列目录。
- [x] 各时间窗口计算正确：5 窗口；后端返回的 current/reference 与 historical trend evidence 同源；all 用全历史 daily 值。
- [x] 当前周期与对照周期口径一致：7/30/90/365 使用同长度上一窗口（V2 trend-v1 证据），all 不设置不存在的上一周期；period_start/end 返回到卡片。
- [x] 迷你图与详细趋势数据一致：`sparkline` 取同一 current.values 或 all daily values；MetricDetailView 用同一 `/metrics/{metric}/series` 真实值。
- [x] 稀疏数据没有过度确定的趋势结论：insufficient_data 文案与数据不足显示；VO2max 等不强行评分；不补 0。
- [x] 跨年数据已复算：annual_trends 12 行与独立脚本一致（workout_count 50→11→4 等）。
- [x] 设备变化与不完整年度已标注：年度 notes + `is_complete_year`/`is_complete`；device_note。
- [x] 手机端卡片布局可用：390 smoke，无溢出，单列卡片。

**G6：通过。**

## 6. 数据核验
- 数据范围：当前 V3 run evaluation_date 2026-12-16；Longevity 90 返回到 24 指标；年度 2024–2026（2024/2026 不完整）。
- 有效样本/天数：卡片 valid_days/calendar_days/minimum_valid_days/sample_count；例如 sparse VO2max 有效天少；sleep_inbed 结束 2026-08-29。
- 抽样方法：独立年度脚本与 Phase 2 的 V3 独立核验；浏览器 smoke 对窗口和卡片计数/内容确认。
- 与独立计算的差异：Phase 3 年度报告发现 V2.1 步数 7,550 与 RHR 60.1 与 DB 不符，采用 DB 并已说明；详情见 `phase-03/annual_trends_validation.md`。

## 7. 未解决问题
- 问题：年度 `is_complete_year` 以每日数据覆盖初末日期为标准；某些指标 2025 全年有效但 VO2max 只有 2025-01-15 起，已标不完整。某些 1 月 1 日/12 月 31 日无样本的年份可能标不完整，这是保守策略。
  - 影响：年度完整性显示更保守，不夸大。
  - 处理建议：后续按指标首末有数据的范围判断；保留当前真实起止日期。
- 问题：卡片数量 24 包括稀疏指标；虽然归入“其他可用指标”，有些用户可能希望默认折叠；当前全部显示。
  - 影响：信息密度略高。
  - 处理建议：后续可折叠类别；当前 1440/390 无溢出。
- 问题：年度值只做了 4 个 V3.0 线索指标，不是对全部 24 指标的年报；年度表不参与评分。
  - 影响：非全面年度报告。
  - 处理建议：后续扩展或明确范围。

## 8. 方向一致性
- 符合 V3.0 产品定位：长期趋势页从首页移出并分组，先看数据/说明，不硬给趋势。
- 保留 V2 数据链路：是，直接查 daily/health_assessments 证据；不更改 V2 表。
- 不破坏 HealthKit：否（接口/数据模型保留，未来可补历史同步）。
- 无虚构数据：是；所有卡片来自 DB 数据。
- 无未经证实结论：是；稀疏项明确不足；年度不完整/设备说明仍在。

## 9. 下一阶段建议
- 是否建议进入下一阶段：**是**（G6 通过）。
- 前置条件：AI 证据用 V3 评分而非旧五维；健康档案显示覆盖率/设备/版本，不改原始导入/隐私边界。
