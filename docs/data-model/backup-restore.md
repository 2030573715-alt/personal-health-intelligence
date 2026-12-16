# 数据库备份与恢复（SQLite）

- 默认数据库：`data/phi.db`（从 `backend/` 运行时 URL 为 `sqlite:///../data/phi.db`）
- 迁移：Alembic；当前 head：`e44b06870772`
- 备份目录：`data/backups/`（Git 忽略，不提交）
- 所用数据库：SQLite 3.45.3，WAL 模式

## 1. 原则

- 数据库处于 WAL 模式时，**不要在服务运行时只 `cp phi.db`**：可能漏掉 `-wal` 中的最近事务。
- 服务运行时使用 SQLite 在线 backup API；本项目提供 `app.db.backup`。
- 恢复后先做 `PRAGMA integrity_check`，再确认 `alembic_version`，最后启动服务。
- 备份文件含健康数据，若未来写入真实数据，应按敏感数据保护；本阶段数据库为空。

## 2. 备份

### 2.1 使用项目命令（推荐）

```bash
cd backend
mkdir -p ../data/backups
STAMP=$(date +%Y%m%d-%H%M%S)
.venv/bin/python -m app.db.backup backup \
  sqlite:///../data/phi.db \
  "../data/backups/phi-${STAMP}.db"
```

输出为备份文件的绝对/相对路径；脚本会创建父目录并执行完整性检查。

### 2.2 使用 sqlite3 CLI

```bash
cd backend
mkdir -p ../data/backups
sqlite3 ../data/phi.db ".backup '../data/backups/phi-$(date +%Y%m%d-%H%M%S).db'"
```

### 2.3 验证

```bash
sqlite3 ../data/backups/phi-YYYYMMDD-HHMMSS.db "PRAGMA integrity_check;"
sqlite3 ../data/backups/phi-YYYYMMDD-HHMMSS.db "select version_num from alembic_version;"
```

期望结果：`ok`；版本为当前 Alembic head。

## 3. 恢复

1. **停止后端服务/导入任务**，确认没有进程连接 `data/phi.db`（`lsof ../data/phi.db` 无输出；不要只关 Vite，Vite 不直接连数据库）。
2. 在恢复前，对当前数据库做安全备份（沿用第 2 节命令）。
3. 恢复：

```bash
cd backend
.venv/bin/python -m app.db.backup restore \
  ../data/backups/phi-YYYYMMDD-HHMMSS.db \
  sqlite:///../data/phi.db
```

4. 验证：

```bash
cd backend
.venv/bin/alembic current
sqlite3 ../data/phi.db "PRAGMA integrity_check;"
```

5. 重新启动后端，访问 `GET /api/v1/system/health`，并再次检查 `alembic current` 与关键表行数。

> 恢复脚本校验备份文件的 `PRAGMA integrity_check`，通过 SQLite backup API 写回目标文件，再检查目标文件的完整性。若目标数据库存在旧 WAL，应先停止服务，由 SQLite 正常 checkpoint/清理；不要手工删除正在使用的 WAL 文件。

## 4. 自动化验证

`backend/tests/test_backup_restore.py`：

1. 在一个临时 SQLite 数据库执行 Alembic 迁移并写入一条 `health_samples`；
2. 关闭连接，调用 `backup_database()` 生成备份；
3. 删除样本并确认表为空；
4. 调用 `restore_database()`；
5. 重新打开数据库，确认样本恢复。

Phase 2 还验证了 `PRAGMA journal_mode=wal`、`PRAGMA foreign_keys=1`。

## 5. 何时备份

- 每次执行新的 Alembic 迁移前。
- 每次批量导入（Phase 3）前。
- 修改/删除数据前。
- 重要分析或导出前。
