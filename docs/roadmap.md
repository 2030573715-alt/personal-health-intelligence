# 后续迭代路线（V3.0 之后：V3.1 / V3.5）

> V3.0 四维评分迭代（Phase 0–8）已完成（2026-12-20，待用户审核）。以下为 V3.0 之后的建议，未获批准前不开始。

本文记录 V2.0 MVP 之后的建议优先级，不是已承诺的交付范围。Phase 8 没有启动下列新功能；V2.1/V2.5 的具体范围需用户确认。

## 当前基线（V2.0 MVP）

- 本机单用户：Apple Health 目录/ZIP/XML → SQLite → 24 项每日指标 → 个人基线 → 五维趋势评估 → FastAPI → Vue 响应式前端 → 可选智谱 AI 洞察/问答。
- 真实数据：1,950,277 条样本、42 类、9 个来源、65 次运动、857 条 ActivitySummary、55 个资产索引；24 指标、14,896 日指标、96 基线、120 评估。
- Phase 8 验证：完整 ZIP 导入/重建、独立原始 XML 重算抽样、重复导入、错误/空数据/API 降级、备份恢复、重启完整性、1440/390 浏览器。
- 已知限制见 [known-issues.md](known-issues.md)。

## V2.1：可靠性与分析深度

| 优先级 | 建议 | 价值 | 验收方向 |
|---|---|---|---|
| P0 | 修复/重测 P6-KI 系列（health_qa live、prompt v2/hash、统计措辞） | 关闭 AI 真实验收缺口与审计版本双关 | 一次真实 health_qa 成功 + validation passed；prompt 版本可区分；真实文本通过禁词审查 |
| P0 | AI 失败重试与人工“只读统计”降级流程统一 | provider 1305 时体验稳定 | 前端明确显示 fallback/重试时间；无新结论不展示 |
| P1 | Apple Health“增量导入”：按文件/内容指纹与包摘要快速跳过重复，保留批次审计 | 当前重复导入 1.28 GB 包仍需完整解析约 7.6 分钟 | 同包二次导入在秒级返回 `records_inserted=0`；新包只入新增 |
| P1 | 异步导入任务/进度条（后台队列，单写者） | 网页上传大包不再阻塞请求 | 上传立即可见进度，失败清理一致，CLI 仍可完成 |
| P1 | 正式鉴权与本地账户 | 当前无登录，只能 loopback | 本机 token/session；401/403；CORS 收紧；审计 |
| P1 | 导出/删除接口与数据生命周期 | 目前只能通过备份恢复回滚，无 UI 删除 | 提供明确导出（不含 Key）与删除确认、审计 |
| P2 | 前端图表按需引入 ECharts、拆 chunk | 当前 MetricChart chunk ~1.1 MB 警告 | 初始加载和图表 chunk 降低；无功能回归 |
| P2 | 自动化浏览器 E2E 纳入测试命令 | Phase 7/8 smoke 是手动 CDP 脚本 | CI/本地一条命令跑 1440/390 + 关键路由；失败非零 |
| P2 | 进一步独立检查覆盖率与基线敏感性（更多日期/窗口） | 当前独立抽样覆盖 7 日期 × 125 日指标行 + 全部 96 基线/120 评估 | 可重复脚本纳入发布前清单 |
| P2 | 新指标/更长窗口/更多趋势视图（如全历史） | 分析深度 | 先更新口径/版本与测试，不改变既有版本含义 |

V2.1 不应该改变核心健康口径而不升版本：`daily-v1`、`baseline-median-iqr-v1`、`trend-v1` 的既有结果须可追溯。

## V2.5：iOS HealthKit 数据桥接

- **Swift/SwiftUI iOS App**：HealthKit 授权、按类型读取/历史批量导入，然后通过本机 API 上传结构化包；**不要**把 HealthKit 原始对象导出逻辑等同于当前 Apple Health XML 导入，需要新的 ingestion 合约和独立验证。
- **增量同步**：HealthKit anchored queries / 本地 anchor 持久化，服务端幂等；明确标注“同步非实时”，不承诺后台必定及时。
- **安全**：iOS 端 token 认证、TLS、本机/私有网络边界；PostgreSQL 或更强并发存储的迁移决策；保留原始数据最小化与 AI 证据边界。
- **可观测性**：导入队列、失败重试、设备/来源可追溯、版本迁移；不在 V2.1 提前开发完整 iOS App（维持 V2.0 边界）。
- AI 只读工具/审计继续复用；开启健康数据分析前征得用户主动授权。

## 决策记录

Phase 8 未加入依赖，未变更数据库 schema，未进入 V2.1/V2.5 开发。路线为建议，待用户确认优先级与范围后再开新阶段。


## V3.0 之后的优先项（待用户审核）

| ID | 事项 | 依据 |
|---|---|---|
| V3.1-01 | 重新验证 V3.0 weekly_summary live（当前 502 `ai_invalid_output`，audit 12）；精简 V3 证据并重试 weekly/health_qa | `reports/v3/phase-07/ai_privacy_validation.md`、docs/known-issues V3-KI-09 |
| V3.1-02 | 步数同组多记录 55,217 分钟细分审计；任何规则变更升 daily 版本并全量回放 | `docs/v3/STEP_DEDUP_RULES.md`、V3-KI-08 |
| V3.1-03 | 睡眠日间段/sleep_inbed 口径核验；睡眠阶段结构条件评分 | V3-KI-04 |
| V3.1-04 | ECharts 按需拆包（MetricDetailView 1.125MB）、devices 摘要缓存（2.47s）、Playwright/CI E2E、鉴权/TLS | `reports/v3/phase-08/performance_report.md`、V3-KI-10 |
| V3.1-05 | 扩展 metric_trend 的 V3 因子证据；主观打卡（压力/情绪/精力）需用户授权与隐私设计 | V3-KI-11 |
| V3.5 | Swift/SwiftUI HealthKit 桥接、增量同步（不宣称实时）、授权与安全 | 原 V2.5 路线保留 |
