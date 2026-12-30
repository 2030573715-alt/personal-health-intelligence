# PHI 桌面启动器

`phi_desktop.py` 是 macOS 与 Windows **共用**的桌面启动器：在本机 `127.0.0.1`
上启动 FastAPI（端口从 8000 起找第一个空闲端口），从同一地址提供构建好的前端，
自动打开默认浏览器，并在 `data/` 目录中创建/迁移 SQLite 数据库。上传 Apple Health
ZIP 成功后自动重建每日指标、个人基线与 V3 四维评分（真实数据约 7 秒）。

- **不包含任何个人健康数据。** 想直接看到已有的数据：把 `data/phi.db`
  （约 1.2 GB）放到 `data/phi.db`；或者在页面 Profile 中导入 Apple Health 导出
  （1.28 GB 的大包建议用源码环境里的命令行导入，见根目录 README）。
- **AI 设置**：在页面 Profile 底部「AI 设置」中填地址/模型/Key（保存在
  `data/ai_settings.json`）；也可在项目根放一个 `.env`（参考 `.env.example`）。
  不配置 AI 也能用其余所有功能。
- 也可以设环境变量 `PHI_DATA_DIR`，把数据库/设置放到别的目录。
- 只监听 `127.0.0.1`，不对外网开放。关闭窗口（或 Ctrl+C）即停止服务。
- `python desktop/phi_desktop.py --check` 只做导入与数据库迁移自检，然后退出。

## 两个平台的分发版本（GitHub 分支）

| 分支 | 平台 | 自带什么 | 用户怎么启动 |
|---|---|---|---|
| `windows-release` | Windows 10/11 x64 | `desktop/PHI.exe`（Python 运行时 + 后端 + 已构建前端） | **双击 `PHI.exe`**，不需要安装任何东西 |
| `macos-release` | macOS | 根目录 `PHI-macOS-启动.command`、`scripts/run_phi.sh`、已构建的 `frontend/dist/` | **双击 `PHI-macOS-启动.command`**（或运行 `scripts/run_phi.sh`）：首次自动安装 Python 依赖，之后直接启动 |
| `main` | 开发 | 源码；构建产物与数据不入库 | 见根目录 README |

两个平台分支都只包含源码与构建产物，**不含**真实健康数据、数据库文件、`.env`
和 API Key。

## Windows：构建

仓库自带 `.github/workflows/windows-exe.yml`，在 GitHub 的 Actions 页面手动运行
「Build Windows EXE」（或 `gh workflow run windows-exe.yml`），完成后下载
`PHI-Windows-exe` 工件即可得到 `PHI.exe`。工作流会在 Windows 上真实启动 exe，
跑 2000 条记录的 HTTP 上传 + 自动重建冒烟测试。

也可以在装有 Python 3.12 的 Windows 上本地构建：

```powershell
cd frontend
pnpm install
pnpm build
cd ..
python -m pip install -r backend/requirements-dev.txt
python -m pip install pyinstaller==6.22.3
python desktop/build_exe.py        # 产物：desktop/dist/PHI.exe，复制为 desktop/PHI.exe
```

（PyInstaller 不能在 macOS 上跨平台生成 Windows exe，因此由 Windows runner 构建。）

## macOS：本地验证

```bash
./scripts/run_phi.sh --check          # 依赖与数据库迁移自检
./scripts/run_phi.sh                  # 启动并打开浏览器
./backend/.venv/bin/python desktop/build_exe.py   # 可选：macOS 可执行文件 desktop/dist/PHI
```

首次运行 `run_phi.sh` 会自动找 Python 3.11+（需要另一个 Python 时用
`PHI_PYTHON=/path/to/python3.12 ./scripts/run_phi.sh`）、创建 `backend/.venv` 并
安装 `backend/requirements.txt`；之后每次直接启动。
