# 个人健康智能分析系统 PHI —— Windows 版安装使用说明

> 本分支是**可直接下载使用**的 Windows 64 位版本：`desktop/PHI.exe` 已打包好
> Python 运行时、后端与前端页面，**不需要安装 Python、Node.js 或数据库**。

## 一、三步开始使用

1. 下载本分支（GitHub 页面点 **Code → Download ZIP**，或 Release 里的压缩包），解压到任意目录。
2. **双击 `desktop\PHI.exe`**。会弹出一个黑色控制台窗口，等 5–10 秒。
3. 默认浏览器自动打开 **http://127.0.0.1:8000/**（8000 被占用时自动用 8001–8009，控制台会显示实际地址）。
   使用期间**保持控制台窗口开着**；关闭窗口或按 `Ctrl+C` 即停止。

- 要求：Windows 10 / 11，64 位。
- 这是未签名的程序；若弹出「Windows 已保护你的电脑」，点 **更多信息 → 仍要运行**。
- 首次启动若提示防火墙，允许本机访问即可（程序只监听 127.0.0.1，不对外网开放）。

## 二、数据从哪里来

`PHI.exe` **不包含任何个人健康数据**。首次打开是空状态，有两种方式得到数据：

- **导入自己的 Apple Health 导出**：打开页面左侧 **Profile → 健康档案 → 导入数据**，选择导出 ZIP（或 `.xml`）上传。
  导入成功后会自动重建每日指标、个人基线、五维评估和 V3 四维评分（1.95 M 条真实数据约 7 秒）。
  上传成功后页面顶部会出现「本次导入完成」；若看到旧数据或想重算，点同一区域的 **重新整理分析**。
- **直接放入已有数据库**：把旧电脑的 `data\phi.db` 复制到与 `PHI.exe` **同级**的 `data\` 文件夹（没有就新建），再启动即可。
  注意 `PHI.exe` 位于 `desktop\`，所以数据库路径是 `desktop\data\phi.db`（如果只复制了 exe 到别处，路径随 exe 位置）。
  SQLite 文件在 macOS / Windows 通用。

- 第一次启动会在 exe 旁自动创建 `data\phi.db`（空库）与 `data\ai_settings.json`。
- 大包（约 1.28 GB）首次导入约需 7–8 分钟，期间不要关闭窗口；建议先确认磁盘剩余空间 ≥ 2 GB。
- 已修复 Windows 上传时的 `too many SQL variables` 问题；如你用的是旧 exe，请换成最新版（覆盖 exe，`data` 文件夹保留）。

## 三、AI 功能（可选）

不配置 AI 也能使用全部指标、趋势与评分页面。需要 AI 摘要/问答时：
打开页面 **Profile → AI 设置**，填写接口地址、模型与 API Key，点「测试连通性」即可（设置保存在 `data\ai_settings.json`，只在本机）。
也可以把 `PHI.exe` 同级放一个 `.env`（参考仓库根的 `.env.example`）。

## 四、常见问题

| 现象 | 处理 |
|---|---|
| 双击没反应 / 一闪而过 | 在控制台里看最后几行输出；或打开 PowerShell 运行 `desktop\PHI.exe` 查看报错 |
| 浏览器没自动打开 | 手动打开控制台显示的地址（默认 `http://127.0.0.1:8000/`） |
| 页面显示「无法连接后端」 | 确认控制台窗口还开着、8000 端口没被其它程序占用 |
| 想换端口 | `PHI.exe --port 8123`，然后打开 `http://127.0.0.1:8123/` |
| 想换数据目录 | 设置环境变量 `PHI_DATA_DIR=D:\phi-data` 后再运行（数据库与设置都会放到该目录） |
| 上传报错 | 页面会显示 `导入失败 · 错误代码`；把错误截图发给维护者。失败批次已回滚，可直接重试 |

## 五、开发者在仓库里怎么找到它

- `desktop/PHI.exe` 由 PyInstaller 打包；源码在 `desktop/phi_desktop.py`、`desktop/build_exe.py`。
- 重新构建：推送后到 GitHub **Actions → Build Windows EXE → Run workflow**，下载 `PHI-Windows-exe` 工件，
  用新版覆盖 `desktop/PHI.exe` 并提交到 `windows-release` 分支。
- 校验：`PHI.exe` 的 SHA-256 见本分支 `desktop/PHI.exe.sha256`。
