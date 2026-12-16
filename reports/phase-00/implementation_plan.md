# Phase 0 实施计划（Phase 1–8）

- 项目：Personal Health Intelligence（PHI）
- 依据：[V2.0《个人健康系统初步构建》](../../docs/V2.0《个人健康系统初步构建》.md)
- Phase 0 证据：[环境审计](environment_audit.md)、[数据包审计](data_package_audit.md)、[自审核](self_review.md)
- 当前阶段：**Phase 0 已完成，等待用户/主控审核；未开始 Phase 1**
- 本计划只覆盖实施路线，不包含尚未编写的功能代码。

---

## 1. 已确定的项目基础

| 项目 | 决定 |
|---|---|
| 项目根 | `/Users/a1-6/Documents/deepseek-harness/default-workspace/personal-health-intelligence` |
| 后端 | Python 3.12.7 + FastAPI + SQLAlchemy 2.x + Alembic + SQLite |
| 后端虚拟环境 | `backend/.venv`（建议，不污染系统 Anaconda） |
| 前端 | Node 24 + pnpm + Vue 3 + TypeScript + Vite + Element Plus + ECharts |
| 数据库 | SQLite（WAL、索引、事务、Alembic 迁移），Repository 层隔离未来 PostgreSQL |
| AI | 智谱 GLM Flash API；模型 ID/Base URL/Key 全部环境变量化；默认关闭 |
| 首期导入 | 主 XML；实际数据包是目录，同时支持 ZIP 上传 |
| 实际数据路径 | `/Users/a1-6/Downloads/apple_health_export/`（只读，不复制进仓库） |
| 阶段结束方式 | 每个 Phase 产出 `reports/phase-XX/self_review.md`，通过对应闸门并经用户确认后再进入下一阶段 |

### 1.1 重要范围约束（来自任务书）

- 单用户本地系统，不做多租户 SaaS。
- 不把 Apple Watch Series 5 / Series 11 拆成两套指标体系；统一分析，保留 source/device 追溯。
- AI 只解释后端确定性计算结果；AI 不直接算指标、不查 SQL、不读任意文件。
- 默认不把原始 XML、GPS、ECG、逐跳 BPM、姓名/生日/设备唯一标识发送给模型。
- 不生成未经验证的 0–100 健康分数；不宣称医疗诊断、疾病预测或治疗建议。
- 缺失数据不填 0；数据不足必须显示 `insufficient_data`。
- 不对原始数据文件做覆盖、移动、重命名或删除。

---

## 2. 数据边界与范围决定（待审核）

以下为基于 Phase 0 审计提出的默认方案；其中标注“待确认”的项建议在进入相应 Phase 前确认。

| 项目 | 默认方案 | 原因 |
|---|---|---|
| 主 XML 导入 | 导入 `导出.xml` 的顶层 `Record`、`Workout`、`ActivitySummary` | 实际数据的主数据；顶层计数可与源核对 |
| CDA | 默认跳过，导入报告明确记录“冗余：5 类重复” | 342,175 条 observation 与主 XML 重复，无额外临床信息 |
| ECG | 只检测、计数、保留原文件，不进入健康样本表 | 11 条 30 秒单导联，非 MVP 核心指标；不可用于自动诊断 |
| GPX | 只检测、计数、保留原文件，不进入健康样本表、不发送给 AI | 精确位置高敏感；MVP 不做路线分析 |
| HRV 逐跳 | 计数（4,256 条 / 234,051 beats），MVP 只持久化 SDNN | 逐跳数据会显著增加存储与复杂度；原始 XML 保留 |
| Workout | 单独 `workouts` 表，保留活动类型、时长、距离、能量、心率、来源 | 运动时长/次数是 MVP 核心指标；独立建模更清晰 |
| ActivitySummary | 单独 `activity_summaries` 表（857 行），每日活动圆环汇总 | 提供 Apple 官方日汇总，适合作为活动能量/锻炼/站立的主来源 |
| 步数合并 | Phase 4 评估 Watch 优先、日最大、时段源优先等规则；**进入 Phase 4 前需确认最终口径** | 837 天 Watch/iPhone 重叠，原始求和不可用 |
| 活动能量/锻炼时间 | 优先使用 ActivitySummary；缺失时回退到 Record | ActivitySummary 已由 Apple 做日汇总；原始记录保留 |
| 实际导入方式 | CLI 本地目录导入 + API ZIP 上传；实际 1.28 GB 包优先本地路径导入 | 数据包是目录且很大；产品仍要支持 ZIP/XML 上传 |
| 数据存储位置 | 原始文件留在 Downloads；数据库在项目 `data/`（不入 Git）；不复制原始 XML 到仓库 | 隐私与磁盘；原始包校验值保留 |
| 身份信息 | 保留必要字段用于来源追溯；UI 展示与 AI 输入使用脱敏标签 | 源文件含姓名/生日/设备名 |
| AI Key | 用户稍后提供；`AI_ENABLED=false` 时系统仍完整可用 | 当前环境未配置 Key；不阻塞 Phase 1–5 |

> 如果主控希望“ECG/GPX 在 V2.0 就必须进入数据库/展示”，需要调整本计划；当前建议保持 MVP 边界。

---

## 3. 目标架构与目录

```text
personal-health-intelligence/
  backend/
    app/
      main.py
      api/v1/
        system.py
        imports.py
        metrics.py
        assessments.py
        insights.py
        ai.py
        reports.py
      core/
        config.py
        logging.py
        errors.py
        security.py
      db/
        base.py
        session.py
        migrations/
      models/
      schemas/
      repositories/
      services/
      importers/
        apple_health_xml.py
        apple_health_zip.py
        package_inspector.py
        dedupe.py
      analytics/
        daily_metrics.py
        baselines.py
        trend_rules.py
        assessments.py
      ai/
        client.py
        tools.py
        prompts.py
        service.py
    tests/
    requirements.txt
    requirements-dev.txt
  frontend/
    src/
      api/
      components/
      views/
      router/
      stores/
      types/
    package.json
    pnpm-lock.yaml
    vite.config.ts
    vitest.config.ts
  data/
    raw/            # 不存放原始数据包；仅测试夹具时可用，且不入 Git
    processed/
  docs/
  reports/
  .env.example
  .gitignore
  README.md
```

- API 统一前缀 `/api/v1`。
- 前端只通过 API 获取数据，不直接接触数据库/文件系统。
- 未来 iOS App 复用同一套 `/api/v1`，不依赖浏览器 Session。
- 默认只监听 `127.0.0.1`；在未设计鉴权前不暴露公网。

---

## 4. 数据模型草案（Phase 2 实施前还会按真实 XML 复核）

在任务书建议实体基础上，为真实数据新增两个小表：`workouts` 和 `activity_summaries`。

### 4.1 `health_samples`

- `id`
- `sample_type`（原始类型标识，如 `HKQuantityTypeIdentifierHeartRate`）
- `value_numeric`（可空）
- `value_text`（可空）
- `unit`（标准单位）
- `original_unit`
- `start_time_utc`、`end_time_utc`
- `original_tz_offset_minutes`
- `local_date`（Asia/Shanghai 日期，便于日汇总）
- `source_name`、`source_version`
- `device_name`、`device_hardware`、`device_software`
- `source_record_id`（当前 XML 无稳定 ID，先为空；metadata 中有 sync ID 时可填）
- `source_hash`（稳定指纹，唯一约束）
- `metadata_json`
- `import_batch_id`
- `created_at`

索引：`(sample_type, start_time_utc)`、`(local_date, sample_type)`、`(import_batch_id)`；`source_hash` 唯一。

### 4.2 `workouts`

- `id`
- `workout_activity_type`
- `start_time_utc`、`end_time_utc`
- `duration_min`
- `distance_km`
- `active_energy_kcal`
- `avg_heart_rate`
- `max_heart_rate`
- `source_name`、`source_version`
- `device_name`
- `source_hash`（唯一）
- `metadata_json`
- `import_batch_id`
- `created_at`

### 4.3 `activity_summaries`

- `id`
- `local_date`
- `active_energy_kcal`、`active_energy_goal_kcal`
- `exercise_time_min`、`exercise_goal_min`
- `stand_hours`、`stand_goal_hours`
- `move_time_min`、`move_goal_min`
- `source_hash`（唯一）
- `import_batch_id`
- `created_at`

### 4.4 其他实体

- `import_batches`
- `daily_metrics`
- `health_baselines`
- `health_assessments`
- `health_insights`
- `sync_state`（预留）

### 4.5 幂等指纹设计

由于 `Record`/`Workout` 没有稳定 UUID：

- `source_hash = SHA-256` 的组合字段：
  - Record：`type + start + end + value + unit + sourceName + sourceVersion + 规范化设备字段 + 可选 sync ID`。
  - Workout：`activityType + start + end + duration + distance + energy + sourceName + 规范化设备字段`。
  - ActivitySummary：`dateComponents + 各字段值`。
- **不把** device 字符串中的内存地址（`0x...`）纳入指纹。
- 同一来源、同一时间、同一值的重复样本合并；不同来源的同一时间/值保留为不同来源记录（除非日汇总规则另有规定）。
- 预期用 Phase 0 的 `Record` 类型计数和 1,950,277 顶层记录数做端到端核对。

---

## 5. Phase 1–8 分阶段计划

### Phase 1：项目骨架与工程规范

**目标**：有可启动、可测试、可文档化的前后端空骨架。

任务：

1. 初始化项目根 Git 仓库；创建 `.gitignore`（忽略 `.venv`、`.env`、数据库、原始/处理数据、缓存）。
2. 创建 `backend/.venv`（Python 3.12.7）、`requirements.txt`、`requirements-dev.txt`。
3. FastAPI 应用：配置、日志、统一异常、`GET /api/v1/system/health`。
4. Vue 3 + TS + Vite 前端：基础布局、后端健康检查调用；pnpm lockfile。
5. `.env.example`：数据库路径、AI 相关变量（默认关闭）、CORS。
6. 建立 `README.md`（启动、测试、配置、数据路径）；复制任务书到 `docs/`（已完成）。
7. 创建 `docs/architecture/`、`docs/decisions/`；把本计划归档。
8. 后端 pytest：健康检查、配置、错误处理；前端 Vitest：健康检查组件/请求。

验收/闸门 G1：

- 后端 `uvicorn` 实际启动；`curl /api/v1/system/health` 返回成功。
- 前端 `pnpm dev` 可访问并展示后端状态。
- 后端/前端测试命令实际通过。
- 前端不含 API Key；`.env`/数据库/原始数据不入 Git。
- README 命令在当前机器复跑通过。

### Phase 2：SQLite 数据层与迁移

**目标**：可重建、可迁移、可查询、可回滚的本地数据层。

任务：

1. SQLAlchemy 2.x 模型与 Alembic 初始迁移。
2. 实现 `health_samples`、`workouts`、`activity_summaries`、`daily_metrics`、`health_baselines`、`health_assessments`、`health_insights`、`import_batches`、`sync_state`。
3. Repository/DAO 层；SQL 细节不进入 API 层。
4. SQLite WAL、外键、批量写入、事务、连接管理。
5. 唯一约束/幂等约束与失败回滚测试。
6. 数据库备份/恢复说明与脚本。
7. 写 `docs/data-model/`，确保与数据库一致。

验收/闸门 G2：

- 空数据库可由迁移创建。
- 重启后数据存在；增删改查可用。
- `source_hash` 幂等测试通过；事务失败回滚。
- 关键查询有索引；Repository 隔离。
- 文档与数据库一致。

### Phase 3：Apple Health 导入与清洗

**目标**：真实数据包可导入，重复导入不膨胀，失败可恢复。

任务：

1. 包检测：目录与 ZIP；安全检查（Zip Slip、符号链接、体积/文件数/压缩比限制）。
2. lxml 流式解析主 XML；只导入顶层 `Record`，统计嵌套重复。
3. 解析 42 类 Record：数值/分类值、单位、时区、source/device、metadata；不支持类型标记“待支持”。
4. Workout 解析：活动类型、时长、距离、能量、心率、来源；ActivitySummary 解析。
5. 去重与批次：`source_hash` 唯一；批量事务；`import_batches` 计数与错误摘要。
6. 导入进度/状态轮询；失败批次回滚/可识别。
7. 检测附属文件：ECG CSV、GPX、CDA；只计数/记录，不进入核心表。
8. 数据质量报告：总数、类型分布、时间范围、无效/重复/跳过、来源统计。
9. 实际数据包只读导入；端到端核对 1,950,277 顶层记录、42 类、65 次运动、857 条 ActivitySummary。

验收/闸门 G3：

- 实际包导入成功；解析内存可控（目标：单进程峰值远低于 1 GB）。
- 导入前后数量解释清楚；重复导入记录数不增加。
- 真实样本可回溯到源 XML；时间/单位/睡眠/HRV 关键类型抽样核对。
- 失败可恢复，无脏批次；CDA/ECG/GPX 被明确统计。
- 不以合成数据替代正式验收。

### Phase 4：每日汇总与个人基线

**目标**：把原始样本转为可查询、可解释的每日指标和个人基线。

任务：

1. 定义指标注册表：每个指标的聚合方式、单位、方向、来源优先级、最小样本要求。
2. 实现日汇总：
   - 心率：日均值/最小/最大/样本数；
   - 静息心率、HRV SDNN：日均值/样本数；
   - 睡眠：按夜间（早晨本地日期）汇总入睡分期，单独保存 InBed/Awake；
   - 步数：跨设备合并（需先确认规则）；
   - 活动能量/锻炼时间/站立：ActivitySummary 优先，Record 回退；
   - 运动：次数/时长/距离；
   - VO₂max、血氧：稀疏指标，按最低样本要求处理。
3. 有效天数、样本数、覆盖率；缺失日不写 0。
4. 7/30/90/365 天与全历史查询。
5. 个人基线：用于后续趋势；建议中位数/IQR 或截尾均值，记录算法版本和样本量。
6. 对跨来源频率差异做显式规则（先按来源聚合，再按来源优先级合并）。
7. 自动化测试：边界、缺失、稀疏、跨设备、跨午夜睡眠。

验收/闸门 G4：

- 每日汇总可从标准化记录复算。
- 单位/口径/来源规则写入文档。
- 不同采样频率不被错误等权；缺失不填 0。
- 覆盖率可查询；基线排除无效数据；稀疏指标不强行判趋势。
- 真实数据抽样与独立计算一致（至少覆盖 3 个不同日期、3 类指标）。

### Phase 5：趋势分析与健康评估引擎

**目标**：产出可追溯、可测试、非诊断性的趋势与五维评估。

任务：

1. 当前周期 vs 上一周期、当前周期 vs 个人基线。
2. 稳健统计：中位数/IQR、移动平均/斜率、连续变化天数。
3. 每个指标的方向规则（不是“越高越好”）：

| 指标 | 方向/判断原则 |
|---|---|
| 静息心率 | 相对个人基线持续升高通常需关注；降低通常为改善；结合训练/疾病/酒精等 |
| HRV | 以个人基线为中心；持续低于基线需关注，不能简单“越高越健康” |
| 睡眠时长 | 以个人基线和 7–9 小时参考；持续偏短/波动大需关注 |
| 步数/活动能量/运动量 | 相对个人基线；持续下降需关注；不鼓励无上限增加 |
| VO₂max | 相对个人基线；持续下降需关注；样本不足不判趋势 |
| 血氧 | 只有限数据；低于个人基线/异常值谨慎提示，不作诊断 |
| 心率 | 结合基线/上下文；异常高/低只提示观察与复测 |

4. 实现 `improving/stable/declining/fluctuating/out_of_baseline/insufficient_data`。
5. 五个维度：心脏与心率、睡眠与恢复、运动与体能、日常活动、身体状态与活力。
6. 综合状态只用“稳定/值得关注/数据不足”，不生成 0–100 分数。
7. 证据 JSON：时间窗、有效天数、样本数、当前值、参照值、算法/规则版本。
8. 关联只做描述性统计，不写因果。
9. 单日波动不触发持续异常；数据不足优先返回 `insufficient_data`。
10. 规则边界/医疗措辞/单元测试/边界测试。

验收/闸门 G5：

- 每个核心指标有明确方向规则。
- 单日波动不会直接触发持续异常；数据不足有明确标签。
- 同一输入、同一版本结果可复现；每条结论能追溯到数据。
- 综合不掩盖单项异常或缺失；无诊断性措辞。
- 规则边界测试通过。

### Phase 6：GLM AI 服务

**目标**：AI 仅作为“解释层”，基于后端结构化证据输出。

任务：

1. 智谱 GLM 客户端：模型 ID/Base URL/Key/超时全部环境变量；默认 `AI_ENABLED=false`。
2. `zhipuai` SDK 或 `httpx` 官方 HTTP；超时、重试、限流、错误回退。
3. 只读工具层：
   - `get_metric_summary(metric, period)`
   - `compare_periods(...)`
   - `get_health_assessment(period)`
   - `get_data_coverage(metric, period)`
   - `get_recent_insights(period)`
4. 周报/月报、趋势解释、自然语言问答；结构化证据注入。
5. 输出格式校验、敏感内容过滤、提示词版本、模型 ID、请求状态/审计信息。
6. 数据最小化：不发送 XML/GPS/ECG/逐跳 BPM/姓名/生日/设备唯一标识；不发送原始 sourceName。
7. AI 关闭/失败时 Dashboard、趋势、评估仍正常；UI 明确错误。

验收/闸门 G6：

- API Key 只在后端；模型配置不硬编码；AI 只能访问工具层。
- AI 回答中数值能与后端结果对应；数据不足会说明。
- 不作诊断、不把相关性说成因果；不发送禁止数据。
- 超时/额度耗尽有降级；AI 关闭不影响非 AI 功能。
- 使用 mock 跑通单元/集成；真实 Key 可用后补真实联调。**真实联调是 Phase 8 的前置条件。**

### Phase 7：Web 前端

**目标**：真实 API 驱动的响应式单用户界面。

任务：

1. 导航、响应式布局、主题与基础组件。
2. Dashboard：更新时间、核心卡片、总体状态、2–3 条洞察、数据覆盖。
3. 五个专项评估页面；长期趋势页面（7/30/90/365/全历史）。
4. AI 洞察与对话页面；显示模型/证据/错误/关闭状态。
5. 健康档案/导入页面：导入批次、来源、覆盖率、数据不足、删除/导出接口说明。
6. ECharts 图表全部来自真实 API；加载/空/错误/无权限状态。
7. 手机浏览器布局。
8. 前端不包含密钥；API base URL 可配置。

验收/闸门 G7：

- 主要页面可访问；时间范围切换有效；单位/时间/趋势标签一致。
- 数据不足不显示误导性图表/结论；图表不是静态假数据。
- 移动/桌面布局可用；AI 错误/依据可见。
- 端到端走通真实后端。

### Phase 8：全链路测试与交付

**目标**：从实际数据包到 UI/AI 的完整、可重复、可恢复交付。

任务：

1. 实际包完整导入：核对 1,950,277 顶层记录、42 类、65 次运动、857 条 ActivitySummary、9 个来源。
2. 独立抽样核对每日指标/基线/趋势（至少 3 个日期、3 个维度）。
3. Dashboard、五维评估、趋势、AI（如 Key 可用）。
4. 重复导入、错误文件、空数据、超大文件、API 超时/失败。
5. 数据库备份/恢复；服务重启后完整性。
6. 检查 AI 证据链、敏感数据最小化、日志不含 Key/原始敏感记录。
7. 已知问题与后续版本建议。
8. 部署/使用文档；V2.1/V2.5 路线。

验收/闸门 G8：

- 完整链路可从头到尾运行。
- 关键指标与独立抽样一致；重复导入不污染；AI 结论有证据。
- 备份恢复实际测试；所有测试结果真实记录。
- README 能让另一位开发者按步骤启动。

---

## 6. 关键算法与测试策略

### 6.1 每日汇总口径（Phase 4 定稿）

| 指标 | 日汇总 | 来源优先级 | 说明 |
|---|---|---|---|
| 心率 | 均值/最小/最大/样本数 | Watch5 + Watch11 合并；无 Watch 时回退其他 | 保留每源样本数 |
| 静息心率 | 日均值 | Watch；回退其他 | 通常 1 条/日 |
| HRV SDNN | 日均值/样本数 | Watch | 逐跳数据只计数 |
| 睡眠 | 入睡总分钟 + 分期分钟 | Watch；回退 iPhone/其他 | 只加 Asleep 分期；按早晨日期归属 |
| 步数 | 日总量（合并估算） | 待定：Watch 优先/日最大/时段源优先 | 保留 source breakdown；Phase 4 做对照 |
| 活动能量 | 日总量 | ActivitySummary 优先；回退 Watch Record | 记录方法 |
| 锻炼时间 | 日总分钟 | ActivitySummary 优先；回退 Record | 记录方法 |
| 站立 | 日站立小时 | ActivitySummary | |
| 运动 | 次数/时长/距离 | 全部 Workout | 保留来源 |
| VO₂max | 日均值/样本数 | Watch | 稀疏，要求最低样本 |
| 血氧 | 日均值/最小值/样本数 | Watch；手动单独标记 | 百分比换算，谨慎提示 |

### 6.2 数据充分性阈值（建议，Phase 5 评审）

- 7 天窗口：最少 4 个有效日；
- 30 天窗口：最少 15 个有效日；
- 90 天窗口：最少 45 个有效日；
- 365 天窗口：最少 180 个有效日；
- 基线：至少 30 个有效日（优先 90 天窗口）；
- 稀疏指标（VO₂max、血氧）：除天数外，要求最少 5 个有效样本；不满足返回 `insufficient_data`。

### 6.3 测试层次

- 后端单元测试：类型映射、单位转换、时间/时区、睡眠归夜、去重/幂等、步骤合并、基线/趋势边界。
- 后端集成测试：SQLite 迁移、导入批次、事务回滚、API 错误格式、Repository。
- 前端单元/组件：API 客户端、空/错/加载状态、图表数据转换。
- 端到端：真实数据包导入 → 每日汇总 → 评估 → Dashboard；AI 可用时补真实问答。
- 合成数据只用于单元/边界夹具；**正式验收使用真实数据包**，不虚构数据冒充结果。

---

## 7. 风险、依赖与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 当前无 Git 仓库 | 无法审查/回滚 | Phase 1 初始化并提交 Phase 0 基线 |
| 实际包不是 ZIP | 上传 API 不能直接用 | 支持本地目录导入 + ZIP 上传；实际包用 CLI 路径导入 |
| 1.95M 记录/SQLite 写入 | 导入慢/请求超时 | 流式 + 批量事务 + 进度轮询 + WAL；同时可用 CLI |
| 步数多来源重叠 | 日指标不一致 | Phase 4 先对照候选规则；保留 source breakdown 与质量标记 |
| 睡眠分期重叠 | 睡眠时长虚高 | 只汇总 Asleep 分期；InBed/Awake 单列 |
| 百分比 0–1 刻度 | 展示差 100 倍 | 统一单位转换；保留原始值和 conversion |
| HRV 逐跳数据 | 存储/内存压力 | MVP 只存 SDNN；逐跳仅计数；原始 XML 保留 |
| 源名含姓名/设备内存地址 | 隐私/幂等 | 展示脱敏；device 地址不参与指纹；AI 不接收 |
| 缺 AI Key | Phase 6 真实联调阻塞 | Phase 1–5 先做；Phase 6 mock/禁用；验收前补 Key |
| npm 超时偶发 | 安装失败 | 重试/镜像；使用 pnpm lockfile |
| 私有 HealthKit 探针 | 误用合规风险 | 不纳入 MVP；未来单独审查 |
| 缺临床信息 | 不能诊断/预测 | 产品与 UI 明确定位；禁止医学结论 |
| 1.28GB 上传 | 浏览器/API 压力 | 本地 CLI 导入；ZIP 上传设置体积与超时限制；后续可做分片 |

---

## 8. 需要用户/主控确认的事项

1. **项目根位置**：是否同意使用 `.../personal-health-intelligence` 作为新项目根？
2. **运行环境**：是否同意使用系统 Python 3.12.7 创建 `backend/.venv`，而不是 DSH runtime？
3. **导入方式**：是否接受“CLI 本地目录导入 + API ZIP 上传”的双路径？实际 1.28 GB 包优先本地导入。
4. **数据边界**：是否同意 CDA 跳过、ECG/GPX 只保留原文件不进入 MVP 分析、HRV 逐跳不持久化？
5. **ActivitySummary**：是否同意作为活动能量/锻炼时间/站立小时的主汇总来源？
6. **步数合并**：Phase 4 前需确认最终规则；可以先用“按日源最大值”作为候选基线，不能直接使用原始求和。
7. **AI Key/模型**：请提供 `ZHIPU_API_KEY`、可用模型 ID，并确认是否允许把聚合健康摘要发送给智谱服务；`AI_ENABLED` 默认关闭。
8. **Git**：是否同意 Phase 1 在项目根初始化 Git 并提交 Phase 0 报告为基线？

以上第 1–4、6 项会影响 Phase 1–4 的实现；第 5 项建议采用；第 7 项只阻塞 Phase 6 真实联调。

---

## 9. 当前状态与停止点

- Phase 0 审计已完成；三份报告与自审核报告已生成。
- **未开始 Phase 1**：没有 FastAPI/Vue 代码、没有安装依赖、没有初始化 Git、没有写入数据库。
- 下一步：等待用户/主控审核 Phase 0 报告与本计划，确认第 8 节事项后进入 Phase 1。
- 在审核通过前，不继续实施。
