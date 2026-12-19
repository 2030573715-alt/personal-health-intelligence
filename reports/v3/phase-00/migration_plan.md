# V3.0 Phase 0 — 增量迁移方案

> 原则：增量、保留 V2 数据链路、原五维表不动、双轨 API/UI 直到 V3 通过 G8。

## 1. 保留 / 修改 / 新增 / 废弃（逐模块）

| 路径/模块 | 决定 | 说明 |
|---|---|---|
| `app/importers/**`、`health_samples/source_assets/import_batches` | 保留不动 | 原始数据、幂等、ZIP 安全不破坏 |
| `analytics/daily_metrics.py`、`baselines.py`、`metrics.py` | 保留并核验 | Phase 3 只审计/必要时改步数去重并重算；原 V2 口径 `daily-v1` 保持兼容 |
| `analytics/assessments.py`、`assessment_rules.py`、`health_assessments` | 保留为 legacy | 五维/趋势 `trend-v1` 可供旧 API/回归；V3 不读取它计算分 |
| `api/v1/assessments.py`、`DashboardView.vue`、`DimensionView.vue`、`TrendsView.vue` | UI 退役（代码保留） | V3 导航改用新 `/v3/*` API + 新视图；旧路由可保留但是 V3 导航不进入 |
| `analytics/scoring/**` | **新增** | 四维规则 JSON、因子/维度/总分引擎、解释、重算、规则版本 |
| 新表 `assessment_runs`/`dimension_assessments`/`factor_assessments`/`scoring_rule_versions` | **新增** | 迁移脚本；旧表不删不改语义；可重建；保留旧 rule_version |
| `api/v1/v3/*`（dashboard/assessments/longevity/health-record） | **新增** | 不改旧五维 API 的响应；前端新 API client 指向 V3 |
| `ai/service/tools/prompts` | **修改** | V3 evidence builder 加入四维分/评级/覆盖；旧五维工具保留兼容或标明 legacy |
| `ProfileView` | 修改/扩展 | 增加 V3 覆盖/设备/评分规则版本；保留导入/上传 |
| `App.vue`、`constants.ts`、router | 修改 | 一级导航五块：当前状态/四维评估/长期趋势/AI 洞察/健康档案；旧路径兼容重定向/保持可访问 |
| `style.css`、新组件 | 扩展 | glass、暗色媒体查询、reduced-motion、四瓣花 SVG |
| `docs/`, `reports/v3/`, `README.md` | 新增/更新 | 每 Phase 自审核、进度与 known issues |

**不删除**旧表或旧 API，避免破坏 131 条 backend 回归与 V2 legacy 证据。旧五维 UI 不再是 V3 一级导航的一部分，旧五维数据不再用于 V3 评分。

## 2. V3 新评分数据模型（建议并计划采用）

- `scoring_rule_versions`: rule_version (唯一), algorithm_version, config_json, config_path, effective_from, change_summary, created_at。
- `assessment_runs`: evaluation_date, period_start/end, algorithm_version, rule_version, overall_score/rating (nullable), valid_dimension_count, valid_dimension_weight, status, data_coverage, summary_json, created_at。
- `dimension_assessments`: run FK, dimension_key, score/rating, status, dimension_weight, factor_weight_coverage, data_coverage, valid_factor_count, missing_factor_count, explanation_json。
- `factor_assessments`: run FK, dimension_key, factor_key, score/rating, current_value, unit, baseline_json, anchors_json, coverage_json, included_in_dimension, exclusion_reason, explanation_code, rule_version, explanation_json。

计分快照持久化，重建时只替换当前 (algorithm_version, rule_version) 结果，保留旧版本 run；API 永远从 DB 当前最新 run 读取，不从浏览器计算。

## 3. V3.0 Phase 1–8 实施计划/依赖/风险

| Phase | 内容 | 依赖 | 风险/降级 |
|---|---|---|---|
| 1 | 四维/因子/权重/锚点/最低样本配置 + 评分 spec | Phase 0；数据口径 | 部分因子只展示不评分，避免编造阈值 |
| 2 | 因子→维度→总分引擎、解释/覆盖、规则版本、回放、独立抽样、测试 | G1 配置 | 缺失/归一逻辑错误；用边界测试 |
| 3 | 步数去重审计、重建 daily/baseline、年度趋势复算 | G2；原 V2 去重规则 | 现有按分钟去重已存在；需真实验证重叠/未判定；不直接改原文 |
| 4 | 首页当前状态 API + 四瓣花 + 重点变化 + 数据不足 | G2/G3 | 不显示完整总分不足；10 秒读图；移动/a11y |
| 5 | 四维详情、因子卡、指标下钻、设备/不可比、ECG 不进评分、心理提示 | G4 | 心理为辅助推断；时间窗口/基线数据一致 |
| 6 | 长期趋势卡片墙（分类/窗口/迷你图/跨年） | G5 + 年度复算 | 稀疏项不强行趋势；不完整年度标注 |
| 7 | AI evidence builder/工具/页面/健康档案适配；隐私降级 | G6 | 旧 AI 工具兼容；provider 1305 已知；Key 不外泄 |
| 8 | 全链路回归、评分抽样、空/稀疏/重复/AI 失败、备份恢复、性能、README | G7 | 端到端真实数据；测试耗时 |

计划估算：Phase 0 审计（0.5h）、1-2 规则/引擎（2-3h）、3 数据（1-2h）、4-6 前端（3-4h）、7 AI/档案（1-2h）、8 回归交付（1-2h）。本会话按用户授权连续执行，只在真正阻塞时停。

## 4. 数据安全与回滚

- 原始导出只读；任何重建只写本地 SQLite；
- 改表先做 `data/backups/v3-pre-...db` 备份；迁移可 `alembic downgrade`（新表仅新增，不删旧）。
- V2 `health_assessments`/旧 API 仍可回归，若 V3 失败可回退 UI 路由/停止 V3 写入，不影响历史数据。
