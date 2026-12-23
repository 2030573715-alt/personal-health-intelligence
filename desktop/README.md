# PHI 桌面启动器（Windows exe）

`phi_desktop.py` 是桌面启动器：双击 `PHI.exe` 后，它在本机 `127.0.0.1` 上启动
FastAPI（端口从 8000 起找第一个空闲端口），从同一地址提供构建好的前端，自动打开
默认浏览器，并在 exe 旁的 `data/` 目录中创建/迁移 SQLite 数据库。

- **不打包任何个人健康数据。** 想直接看到你已有的数据：把你的 `data/phi.db`
  （约 1.2 GB）放到 `PHI.exe` 同级的 `data/phi.db`；或者在页面 Profile 中导入
  Apple Health 导出，然后运行 `app.analytics.cli rebuild`（桌面 exe 不含 CLI，
  需在源码环境操作）。
- **不需要安装 Python / Node。** Python 运行时、后端代码、已构建的前端都打在
  单个 exe 里（PyInstaller onefile，解包到临时目录运行）。
- **AI 设置**：在页面 Profile 底部「AI 设置」中填地址/模型/Key（保存在
  `data/ai_settings.json`）；也可在 exe 旁放一个 `.env`（参考仓库根的
  `.env.example`）。不配置 AI 也能用其余所有功能。
- 也可以设环境变量 `PHI_DATA_DIR`，把数据库/设置放到别的目录。
- 只监听 `127.0.0.1`，不对外网开放。关闭控制台窗口（或 Ctrl+C）即停止服务。

## 在 Windows 上构建（推荐：GitHub Actions）

仓库自带 `.github/workflows/windows-exe.yml`，在 GitHub 的 Actions 页面手动运行
「Build Windows EXE」（或 `gh workflow run windows-exe.yml`），完成后下载
`PHI-Windows-exe` 工件即可得到 `PHI.exe`。

也可以在装有 Python 3.12 的 Windows 上本地构建：

```powershell
cd frontend
pnpm install
pnpm build
cd ..
python -m pip install -r backend/requirements-dev.txt
python -m pip install pyinstaller==6.22.3
python desktop/build_exe.py        # 产物：desktop/dist/PHI.exe
```

（PyInstaller 不能在 macOS 上跨平台生成 Windows exe；因此由 Windows runner 构建。）

## 在 macOS 上验证同一份启动器

```bash
cd frontend && pnpm install && pnpm build && cd ..
python desktop/build_exe.py      # desktop/dist/PHI（macOS 可执行文件）
PHI --no-browser --port 8765     # 或直接双击
```
