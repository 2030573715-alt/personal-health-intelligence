#!/bin/bash
# 双击本文件即可在 macOS 上启动 PHI（个人健康智能分析系统）。
# 首次运行会自动创建 backend/.venv 并安装依赖（约 1 分钟，需要联网）。
# 之后每次直接启动；保持本终端窗口开着，关闭即停止服务。
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$SCRIPT_DIR/scripts/run_phi.sh" "$@"
