# Phase 8 数据库备份、恢复与重启完整性报告

- 日期：2026-12-19（Asia/Shanghai）
- 工具：`backend/app/db/backup.py`（`python -m app.db.backup backup|restore`），SQLite backup API + `PRAGMA integrity_check`
- 结论：**完整导入库的备份→人为数据丢失→恢复 1:1 通过；正式库在线备份→实际 restore 前后计数与内容 digest 完全一致；恢复后重启后端通过。**
- 证据：[evidence/backup_restore_summary.txt](evidence/backup_restore_summary.txt)、[evidence/clean_restore.txt](evidence/clean_restore.txt)、[evidence/clean_restore_time.txt](evidence/clean_restore_time.txt)、[evidence/prod_backup_restore.txt](evidence/prod_backup_restore.txt)

## 1. 临时 clean 库的破坏性恢复测试

测试对象：包含完整 1,950,277 样本、两次导入审计（原始 ZIP + 重复）、14,896 daily、96 基线、120 评估、3 条 AI 审计的临时 clean 库。执行前停止后端，确认无连接。

1. **基线快照**：`clean_final_before_backup.json` — counts + daily/baseline/assessment content digest + distinct source hash 等。
2. **备份**：`python -m app.db.backup backup sqlite:////tmp/phi-phase8/db/clean.db /tmp/phi-phase8/backups/clean-full-p8.db`
   - 真实耗时 **11.11 秒**，退出码 0；备份文件 **1,248,141,312 bytes**；`PRAGMA integrity_check` 返回 `ok`。
3. **模拟数据丢失**（只对临时库）：`DELETE FROM daily_metrics WHERE local_date >= '2026-12-01'; DELETE FROM health_insights; DELETE FROM health_baselines WHERE metric='steps';`
   - `daily_metrics 14,896 → 14,599`（-297）；`health_baselines 96 → 92`；`health_insights 3 → 0`。
4. **恢复**：`python -m app.db.backup restore /tmp/phi-phase8/backups/clean-full-p8.db sqlite:////tmp/phi-phase8/db/clean.db`
   - 真实耗时 **25.75 秒**，退出码 0。
5. **恢复校验**：
   - `daily_metrics` 回到 14,896、`health_baselines` 回到 96、`health_insights` 回到 3（1 success + 2 failed 保留）。
   - 全部表 counts、daily digest、baseline digest、assessment digest、标签分布、distinct source hash/types/sources 与备份前**完全相同**（见 `backup_restore_summary.txt` 的 `all counts/digests restored 1:1: True`）。
   - `PRAGMA integrity_check = ok`；`pragma_foreign_key_check` 计数 = **0**。
6. **重启完整性**：重启后端指向已恢复的 clean 库，调用 `/api/v1/system/health` 返回 ok；`/api/v1/imports` total=2；`/api/v1/insights` total=3，ids (3 failed, 2 failed, 1 success)；`/api/v1/assessments/overview?window=30` overall=attention/fluctuating、period_end=2026-12-16；heart_rate 30d valid_days=30、30 points、sufficient=true。记录：[evidence/restart_check.txt](evidence/restart_check.txt)、[evidence/restart_check.txt](evidence/restart_check.txt)。

## 2. 正式库（data/phi.db）的实际备份与恢复

正式库未被修改（先备份、后立即从同一备份恢复验证命令与 WAL 环境）。

1. 确认正式库无连接（当时后端指向 clean 库）。
2. 基线快照：[evidence/prod_before_backup.json](evidence/prod_before_backup.json) — 1,950,277 样本、65 workouts、857 summaries、55 assets、2 批次、14,896 daily、96 baseline、120 assessment、**11 条 insights（3 success + 8 failed）**。
3. **在线 backup API 备份**：`python -m app.db.backup backup sqlite:///../data/phi.db ../data/backups/phi-phase8-pre-restore-20261219-191827.db`
   - 实际耗时 **10.70 秒**，生成文件 **1,248,202,752 bytes**（位于 `data/backups/`；Git 忽略，不提交）；`PRAGMA integrity_check=ok`。
4. **实际 restore**：`python -m app.db.backup restore ../data/backups/phi-phase8-pre-restore-20261219-191827.db sqlite:///../data/phi.db`
   - 实际耗时 **23.81 秒**，退出码 0；`PRAGMA integrity_check=ok`、`pragma_foreign_key_check=0`。
5. **恢复后核对**：[evidence/prod_after_restore.json](evidence/prod_after_restore.json) 的 counts 与 before 完全一致；daily/baseline/assessment digest、标签分布、distinct source hash 全部一致。恢复后启动正式库后端，`/system/health` ok，imports total=2（id1 原导入 / id2 重复 0 新增），insights total=11（含 id 11 success），overview 30=attention/fluctuating。

原始恢复前备份仍在 `data/backups/phi-phase8-pre-restore-20261219-191827.db`，不在 Git 中；`data/phi.db` 除恢复操作外未修改。

## 3. 自动化回归覆盖

`backend/tests/test_backup_restore.py`（包含在 131 条 pytest 中）：

- 临时空库迁移后写入样本 → backup → 删除样本 → restore → 重新查询样本恢复。

本次手工/脚本实测进一步覆盖了 1.2 GB 真实数据量、WAL 文件、digest 对照、正式库与临时库。

## 4. 限制与注意事项

- 备份/恢复必须先停目标库后端/导入任务；Phase 8 实测时目标库无连接。不要用普通 `cp` 复制活跃 WAL 库。该工具使用 SQLite backup API（不依赖复制 `-wal`）；计划内维护建议先停服务。
- 恢复整库回滚，不做单条数据恢复；备份文件包含全部个人健康数据，必须按敏感数据保护。
- 恢复后需再验证 `alembic current`、`PRAGMA integrity_check`、API 与关键行数；本轮实际检查了 integrity_check 与外键，alembic 版本由同一迁移库恢复（`e44b06870772`）。
- 备份/恢复未经跨机器/加密传输测试，见 [docs/deployment.md](../../docs/deployment.md) 与 [docs/data-model/backup-restore.md](../../docs/data-model/backup-restore.md)。
