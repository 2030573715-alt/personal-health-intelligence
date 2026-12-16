# Phase 00 自审核报告

- 阶段：Phase 0（仓库与环境审计）
- 审核时间：2026-12-16 23:10–23:20（Asia/Shanghai）
- 任务书：[V2.0《个人健康系统初步构建》](../../docs/V2.0《个人健康系统初步构建》.md)
- 本阶段状态：**审计完成，等待用户/主控审核**；未进入 Phase 1

---

## 1. 本阶段目标

- 目标：
  1. 检查仓库/工作目录、已有代码、依赖、启动方式和 Git 状态。
  2. 找到 Apple Health 数据包实际路径，检查结构、编码、大小和文件数量。
  3. 检查开发机器内存、磁盘、Python/Node 版本。
  4. 检查已有项目约定、README、测试、配置。
  5. 提交 Phase 1–8 的实施计划，不做大规模代码修改。
- 实际完成：
  - 完成工作区、Python/Node/SQLite/Git/Docker/浏览器/网络审计。
  - 找到并只读校验 `/Users/a1-6/Downloads/apple_health_export/`。
  - 复核 55 个有效文件 SHA-256，全部与 manifest 一致。
  - 流式校验主 XML：1,950,277 条顶层 Record、42 类、65 次 Workout、857 条 ActivitySummary；无缺失 value、无起止时间倒置、无缺 type。
  - 确认 CDA 342,175 条 observation 仅覆盖 5 类且与主 XML 完全重复。
  - 识别已有实现：`apple-health-analysis`（探索性分析）与项目外 `HealthKitProbe`（watchOS research probe）。
  - 生成环境审计、数据包审计、实施计划和本自审核报告。
  - 建立新的项目根目录，复制任务书与数据清单到项目内。
  - 未安装依赖、未初始化 Git、未写业务代码、未修改原始健康数据。

---

## 2. 变更文件

| 文件 | 变更内容 | 新增/修改 |
|---|---|---|
| `personal-health-intelligence/docs/V2.0《个人健康系统初步构建》.md` | 任务书项目内留档副本 | 新增 |
| `personal-health-intelligence/reports/phase-00/environment_audit.md` | 环境审计报告 | 新增 |
| `personal-health-intelligence/reports/phase-00/data_package_audit.md` | 数据包审计报告 | 新增 |
| `personal-health-intelligence/reports/phase-00/implementation_plan.md` | Phase 1–8 实施计划 | 新增 |
| `personal-health-intelligence/reports/phase-00/self_review.md` | 本报告 | 新增 |
| `personal-health-intelligence/reports/phase-00/apple_health_export_manifest.csv` | 55 个有效文件的 SHA-256 清单（从前一轮分析复制） | 新增（复制） |
| `personal-health-intelligence/reports/phase-00/data_package_validation.txt` | 主 XML 只读校验输出 | 新增 |
| `personal-health-intelligence/reports/phase-00/data_package_validation.time.txt` | `/usr/bin/time -l` 时间/内存输出 | 新增 |
| `personal-health-intelligence/reports/phase-00/manifest_verification.txt` | 55 个文件 SHA-256 复核结果 | 新增 |
| `personal-health-intelligence/reports/phase-00/workout_overlap_check.txt` | Keep 与 Watch 运动近时间重叠检查结果 | 新增 |
| `personal-health-intelligence/reports/phase-00/validate_package.py` | Phase 0 只读校验脚本 | 新增 |
| `personal-health-intelligence/reports/phase-00/verify_manifest.py` | SHA-256 复核脚本 | 新增 |
| `personal-health-intelligence/reports/phase-00/check_workout_overlap.py` | 运动近时间重叠只读检查脚本 | 新增 |
| `personal-health-intelligence/` 目录 | 新建项目根目录 | 新增 |

- 未修改：`/Users/a1-6/Downloads/apple_health_export/` 下所有文件。
- 未修改：`apple-health-analysis/` 下已有文件（仅读取作为参考）。
- 未修改：`/Users/a1-6/HermesEnabler/Research/HealthKitProbe/`。
- 未创建任何 `backend/`、`frontend/`、数据库、`.env` 或依赖环境。

---

## 3. 实际执行命令

主要审计命令（均为真实执行；长脚本以文件形式保存或见报告）：

```bash
# 工作区与 Git
pwd
ls -la
git -C . rev-parse --show-toplevel
git -C . status --short
find /Users/a1-6/Documents/deepseek-harness/default-workspace -maxdepth 3 \( -name 'README*' -o -name 'AGENTS.md' -o -name 'pyproject.toml' -o -name 'requirements*.txt' -o -name 'package.json' -o -name 'vite.config.*' -o -name 'docker-compose*.yml' \) -not -path '*/node_modules/*' -not -path '*/.tools/*' 2>/dev/null | head -50

# 系统与工具
sw_vers
uname -m
sysctl -n hw.memsize
sysctl -n hw.ncpu
df -h /Users/a1-6 /Users/a1-6/Documents
python3 --version
node -v
npm -v
pnpm -v
sqlite3 --version
git --version
docker --version
python3 -m venv --help
lsof -nP -iTCP:8000 -iTCP:5173 -sTCP:LISTEN

# Python 依赖可用性（importlib 检查）
/Users/a1-6/anaconda3/bin/python3 - <<'PY'
import importlib
for m in ['fastapi','uvicorn','sqlalchemy','alembic','pydantic','pydantic_settings',
          'pandas','numpy','scipy','pytest','httpx','lxml','pyarrow','zhipuai']:
    try:
        mod=importlib.import_module(m); print(m, getattr(mod,'__version__','installed'))
    except Exception: print(m, 'MISSING')
PY

# 网络、AI 配置与端口
curl -sS -m 8 -o /dev/null -w 'registry.npmjs.org %{http_code}\\n' https://registry.npmjs.org/
curl -sS -m 8 -o /dev/null -w 'open.bigmodel.cn %{http_code}\\n' https://open.bigmodel.cn/
env | cut -d= -f1 | grep -Ei 'ZHIPU|GLM|AI_|OPENAI|ANTHROPIC'

# 数据包只读检查
find /Users/a1-6/Downloads/apple_health_export -type f | wc -l
grep -c '<Record ' /Users/a1-6/Downloads/apple_health_export/导出.xml
grep -c '<Workout ' /Users/a1-6/Downloads/apple_health_export/导出.xml
grep -c '<ActivitySummary ' /Users/a1-6/Downloads/apple_health_export/导出.xml
grep -c '<observation ' /Users/a1-6/Downloads/apple_health_export/export_cda.xml
head -c 3000 /Users/a1-6/Downloads/apple_health_export/导出.xml
tail -c 120 /Users/a1-6/Downloads/apple_health_export/导出.xml
file /Users/a1-6/Downloads/apple_health_export/导出.xml
file /Users/a1-6/Downloads/apple_health_export/export_cda.xml

# 流式主 XML 校验（保存到 reports/phase-00/）
/usr/bin/time -l /Users/a1-6/anaconda3/bin/python3 \
  reports/phase-00/validate_package.py \
  "/Users/a1-6/Downloads/apple_health_export/导出.xml" \
  > reports/phase-00/data_package_validation.txt \
  2> reports/phase-00/data_package_validation.time.txt

# SHA-256 复核与运动重叠检查
python3 reports/phase-00/verify_manifest.py > reports/phase-00/manifest_verification.txt
python3 reports/phase-00/check_workout_overlap.py > reports/phase-00/workout_overlap_check.txt


```

说明：`curl` 的 npm 检查第一次 5 秒超时，随后复测 200；记录在环境审计中。

---

## 4. 测试结果

| 测试项 | 结果 | 证据 |
|---|---|---|
| Git/仓库状态审计 | 通过（确认非 Git 仓库） | `git rev-parse` 输出 `fatal: not a git repository` |
| 环境版本检查 | 通过 | 环境审计第 2–3 节：Python 3.12.7、Node 24.15.0、SQLite 3.45.3 等 |
| 依赖可用性检查 | 通过（记录缺失项） | FastAPI/Uvicorn/zhipuai 缺失；系统 Python 有 SQLAlchemy/Pandas 等 |
| 网络可达性 | 通过（存在一次 npm 初测超时） | npm 复测 200、PyPI 200、Zhipu 200 |
| 原始文件 SHA-256 复核 | 通过：55/55 一致 | `manifest_verification.txt`：`manifest_rows=55`、`missing=[]`、`mismatches=[]` |
| 主 XML 流式解析 | 通过 | `data_package_validation.txt`：`record_total_elements=1950280`、顶层 `Record:1950277`、`record_type_count=42` |
| 顶层/嵌套计数核对 | 通过 | `nested_records={'Workout': 3}`，与“3 条 WorkoutEffortScore 重复呈现”一致 |
| 时间逻辑/缺失值 | 通过 | `records_missing_value=0`、`invalid_start_end_dates=0`、`records_without_type=0` |
| HRV 嵌套数据确认 | 通过 | `hrv_records=4256`、`hrv_beat_samples=234051` |
| 性能/内存观测 | 通过 | `elapsed_seconds=12.89`；`/usr/bin/time -l` 最大 RSS `22,986,752 bytes`（约 22 MiB） |
| CDA 冗余核对 | 通过 | `observation=342175`；5 类计数与主 XML 完全对应 |
| 运动来源重叠检查 | 未发现 10 分钟内同类型重叠 | `workout_overlap_check.txt`：`keep=22 watch_or_other=43 total=65`、`near_overlaps_within_10min=0` |
| 原始数据只读检查 | 通过 | 未写入原始目录；55 个有效文件哈希仍一致 |
| 产品功能测试 | 未执行（Phase 1 尚未开始） | 本阶段没有业务代码，不能声称功能测试通过 |

**未提供的测试**（必须明确）：FastAPI 健康检查、SQLite 迁移、导入、每日汇总、趋势、AI、前端、端到端测试都尚未开始；本报告不声明它们通过。

---

## 5. 验收闸门逐项检查（G0）

- [x] 明确当前仓库和实际目录：工作区 `/Users/a1-6/Documents/deepseek-harness/default-workspace`；项目根已新建为 `personal-health-intelligence`；当前不是 Git 仓库。
- [x] 没有覆盖或修改用户原始数据：原始目录只读；55 个有效文件 SHA-256 复核一致。
- [x] 已记录数据包结构和潜在解析风险：见 `data_package_audit.md` 第 2–5 节；记录了不是 ZIP、1.95M 条记录、嵌套重复、无稳定 UUID、设备内存地址、步数重叠、睡眠重叠、百分比刻度、CDA 冗余等。
- [x] 已识别现有实现，避免重复造轮子：识别 `apple-health-analysis` 为探索性分析（可复用知识、非生产代码）和项目外 `HealthKitProbe`（watchOS/private API research，不用于 MVP）。
- [x] 实施计划与本文档目标一致：`implementation_plan.md` 保持单用户、SQLite、FastAPI/Vue、GLM 解释层、个人基线、无诊断/无 0–100 分数、AI 数据最小化等方向。

**G0 结论：通过；等待用户/主控审核。**

---

## 6. 未解决问题

| 问题 | 影响 | 建议 |
|---|---|---|
| 当前工作区不是 Git 仓库 | 无法追踪/回滚 Phase 变更 | Phase 1 在项目根初始化 Git，`.gitignore` 排除 `.venv`/`.env`/DB/原始数据；提交 Phase 0 基线 |
| `ZHIPU_API_KEY` 未配置 | Phase 6 真实联调与 Phase 8 AI 验收阻塞 | Phase 1–5 先做；Phase 6 先用 mock/`AI_ENABLED=false`；验收前提供 Key/模型 ID |
| 实际数据包是解压目录，无 ZIP | 只做 ZIP 上传会无法导入实际数据 | Phase 3 同时实现本地目录导入（CLI/本地模式）与 ZIP 上传；实际 1.28GB 包优先本地导入 |
| 步数合并规则未最终确定 | 每日步数可能因规则不同而差异大 | Phase 4 前对照候选规则（Watch 优先/日最大/时段源优先）；保留 source breakdown；不得用原始求和 |
| ActivitySummary 是否作为活动日汇总主来源 | 活动能量/锻炼/站立与 Record 求和会差约 2.1% | 建议采用 ActivitySummary 优先、Record 回退；见计划第 2 节 |
| HRV 逐跳数据是否入 MVP 数据库 | 存储/复杂度上升 | 默认只存 SDNN，逐跳计数不持久化；原始 XML 保留；需用户确认 |
| ECG/GPX 是否要在 MVP 展示 | 影响健康档案页面和范围 | 默认只检测/保留原文件，不进核心表；需用户确认 |
| 系统 Python 与项目环境混用风险 | 依赖污染/版本漂移 | 使用 `backend/.venv` + requirements 固定版本 |
| `HealthKitProbe` 使用 private framework | 未来误用/合规风险 | 不纳入 MVP；V2.5 前单独审查 |

---

## 7. 方向一致性检查

- 是否符合 V2.0 产品定位：**是**。仍是“个人健康数据分析与长期趋势评估”，没有扩展为多租户 SaaS 或医疗器械。
- 是否破坏未来 iOS 接入能力：**否**。计划使用 `/api/v1`、Token/无浏览器 Session 依赖的 JSON API，不把核心能力放在前端。
- 是否引入不必要的复杂度：**否**。Phase 0 只做审计与计划；Pydantic、SQLAlchemy、SQLite 等均为任务书指定方向；额外仅建议 `workouts`、`activity_summaries` 两个小表。
- 是否存在未经证实的健康结论：**否**。没有生成任何健康诊断/预测/评分；数据风险均作为待处理问题记录。
- 是否优先使用个人历史基线：**是**。计划中的评估先建个人基线，再做趋势；不使用通用人群均值替代个人基线。
- 是否保留数据来源/单位/时间/覆盖率：**是**。数据模型计划保留 source/device、原始单位、UTC+时区偏移、覆盖率。
- 是否保护敏感健康数据：**是**。原始数据只读、默认本地处理、AI 仅收聚合摘要、不发送 GPS/ECG/逐跳/身份信息。
- 是否存在没有真实实现却在 UI 展示的功能：**否**。Phase 0 没有前端/UI。
- 是否有无法追溯到数据的健康结论：**否**。尚无任何健康结论；计划要求 evidence JSON。
- 本阶段是否应该暂停等待人工审核：**是**。已按任务书停止在 Phase 0。

---

## 8. 下一阶段建议

- 是否建议进入下一阶段：**是，但需用户/主控审核通过后进入 Phase 1**。
- 前置条件：
  1. 确认项目根目录和 Python 虚拟环境方案。
  2. 确认“本地目录导入 + ZIP 上传”双路径。
  3. 确认 CDA/ECG/GPX/HRV 逐跳的 MVP 边界。
  4. 确认是否在 Phase 1 初始化 Git。
  5. 提供 AI Key/模型 ID（只阻塞 Phase 6 真实联调，不阻塞 Phase 1–5）。
- Phase 1 启动后第一步：初始化 Git → 创建 backend/.venv → FastAPI 健康检查 → Vue 前端健康检查 → pytest/Vitest → README；完成后提交 `reports/phase-01/self_review.md` 并再次等待审核。
