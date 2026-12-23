"""Build the one-file desktop executable with PyInstaller.

Run from the repository root (or anywhere):

    python desktop/build_exe.py

It uses the built front-end (frontend/dist) — run ``pnpm build`` in frontend/ first.
On Windows the output is ``desktop/dist/PHI.exe`` (no console dependencies);
on other platforms it is ``desktop/dist/PHI`` for local checks.

This script is also called by .github/workflows/windows-exe.yml.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND_DIST = ROOT / "frontend" / "dist"


def main() -> int:
    if not (FRONTEND_DIST / "index.html").is_file():
        print("frontend/dist is missing. Run: cd frontend && pnpm install && pnpm build")
        return 1

    arguments = [
        str(ROOT / "desktop" / "phi_desktop.py"),
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "PHI",
        "--distpath",
        str(ROOT / "desktop" / "dist"),
        "--workpath",
        str(ROOT / "desktop" / "build"),
        "--specpath",
        str(ROOT / "desktop"),
        "--paths",
        str(BACKEND),
        # data bundled inside the exe
        "--add-data",
        f"{FRONTEND_DIST}{os.pathsep}frontend_dist",
        "--add-data",
        f"{BACKEND / 'alembic.ini'}{os.pathsep}.",
        "--add-data",
        f"{BACKEND / 'app' / 'db' / 'migrations'}{os.pathsep}app/db/migrations",
        "--add-data",
        f"{BACKEND / 'app' / 'analytics' / 'scoring' / 'rules_v3_0.json'}{os.pathsep}app/analytics/scoring",
        # uvicorn imports its protocol/loop implementations dynamically
        "--collect-submodules",
        "uvicorn",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "tkinter",
    ]

    from PyInstaller.__main__ import run

    run(arguments)
    print("Built:", ROOT / "desktop" / "dist" / ("PHI.exe" if sys.platform == "win32" else "PHI"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
