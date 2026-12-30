#!/bin/bash
# 个人健康智能分析系统 PHI — macOS 一键启动（可从任意下载目录运行）
#
# 用法：
#   ./scripts/run_phi.sh                # 首次自动建虚拟环境并打开浏览器
#   ./scripts/run_phi.sh --no-browser   # 不自动开浏览器
#   ./scripts/run_phi.sh --port 8000    # 指定端口
#   ./scripts/run_phi.sh --check        # 只做依赖/数据库自检后退出
#
# 或者在 Finder 里双击仓库根目录的 PHI-macOS-启动.command，效果相同。

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PY="$PROJECT_DIR/backend/.venv/bin/python"

say() { printf '%s\n' "$*"; }
need_pause() { if [ -t 0 ]; then read -r -p "按回车键关闭…" _; fi; }

# ── 已装好依赖：直接启动 ────────────────────────────────────────────────
if [ -x "$PY" ] && "$PY" -c "import fastapi, uvicorn, sqlalchemy, alembic, lxml, pydantic_settings, tzdata" >/dev/null 2>&1; then
  exec "$PY" "$PROJECT_DIR/desktop/phi_desktop.py" "$@"
fi

# ── 首次运行：找 Python 3.11+，创建虚拟环境并安装依赖 ─────────────────────
PYTHON=""
for candidate in "${PHI_PYTHON:-}" python3.13 python3.12 python3.11 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  [ -n "$candidate" ] || continue
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PYTHON="$candidate"
      break
    fi
  fi
done
if [ -z "$PYTHON" ]; then
  say "没有找到 Python 3.11 或更高版本。"
  say "请先安装 Python 3.12（https://www.python.org/downloads/ 或 brew install python@3.12），然后重新运行本脚本。"
  need_pause
  exit 1
fi

say "首次启动：正在准备运行环境（$PYTHON，约 1 分钟，需要联网）…"
if [ ! -x "$PY" ]; then
  "$PYTHON" -m venv "$PROJECT_DIR/backend/.venv" || {
    say "创建 Python 虚拟环境失败。请确认 Python 安装完整，或执行 brew install python@3.12 后重试。"
    need_pause
    exit 1
  }
fi
"$PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install -r "$PROJECT_DIR/backend/requirements.txt" || {
  say "安装 Python 依赖失败（需要联网）。请检查网络后重试。"
  need_pause
  exit 1
}
say "环境准备完成。"
exec "$PY" "$PROJECT_DIR/desktop/phi_desktop.py" "$@"
