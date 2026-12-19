# V3.0 Phase 08 — 性能与构建报告

- 环境：macOS 27.2.1 arm64 / Python 3.12.7 / Node 24.15.0 / SQLite 3.45.3 / 本地 loopback。
- 日期：2026-12-20；数据集：1,950,277 health_samples / 14,896 daily_metrics / 24 指标。

| 操作 | 实测 | 说明 |
|---|---:|---|
| 全量 analytics `rebuild`（daily+baseline+V2 assessment+V3 score） | **6.84s** | Phase 3 实测；数据量 14,896 daily / 96 baseline / 120 legacy assessment + 26 factors/4 dims/1 run |
| 单独 V3 `score` 重建 | **0.25s**（CLI wall 0.59s） | 读取 14,896 daily + 22,791 sleep raw；比全量 rebuild 快 |
| `/v3/health-record/coverage` | **0.01s** | 仅 24 指标聚合 + 最近 30 天 |
| `/v3/health-record/devices` | **2.47s** | `health_samples` 全表 34 组 group by，最大瓶颈；建议缓存/预计算摘要（V3-KI-10） |
| V3 overview/current-status/highlights | 典型 < 0.1s | 只读已存 run + 96 legacy rows + small daily aggregate |
| backend pytest | 144 passed / 4.70s | 1 既有 Starlette httpx warning |
| frontend Vitest | 31 passed / 1.45s | 9 test files（新增 HealthFlower 2） |
| `pnpm type-check` | pass | vue-tsc --noEmit |
| `pnpm build` | **437ms** | 仅 `MetricDetailView` chunk 1,125.19 kB（ECharts 整包）>500 kB 警告；其他 V3 views 6–18 kB / index JS 91.99 kB |
| Browser smoke（1440/390） | 30 PASS，0 FAIL，0 exceptions/console errors | 约 1.6s 等待页面内容；四瓣花 canvas-free SVG；无 overflow；dark/reduced-motion 验证 |

## 结论与限制

- 当前单用户本地 SQLite 性能足够；`/v3/health-record/devices` 2.47s 会使档案页上方摘要较慢（功能正确）；建议 V3.1 对 devices 摘要做缓存或预计算（以 data updated time 为键）。
- ECharts 整包导致 MetricDetailView chunk 1.1MB 警告；V3.1 按需引入/动态 import 可优化。现有 lazy route 已隔离首屏。
- 没有做规模化并发或跨机器性能测试；V3.0 单用户 loopback 不承诺多用户吞吐。
- 浏览器 smoke 是手动 CDP 脚本，等待时间是经验值不是 LCP 测量；无自动性能预算/CI（V3-KI-10）。
