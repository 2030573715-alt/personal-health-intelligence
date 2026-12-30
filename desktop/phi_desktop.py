"""PHI desktop launcher — one process, no Node/Python needed.

Double-click PHI.exe.  It starts the FastAPI app on 127.0.0.1 (a free port
starting at 8000), serves the built front-end from the same origin, opens the
default browser and creates the database in ``data/`` beside the exe.

The exe bundles the Python runtime, the backend source and the built frontend;
it does NOT bundle any personal health data.  Put an existing ``phi.db`` in
``data/`` beside the exe (or import a new Apple Health export from the UI).
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HOST = "127.0.0.1"


def _base_dir() -> Path:
    """The folder the exe (or, in source mode, the repo) lives in."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def _resource(rel: str) -> Path:
    """Read-only files bundled into the exe (PyInstaller _MEIPASS)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / rel
    return Path(__file__).resolve().parents[1] / rel


def _load_env_file(path: Path) -> None:
    """Load an optional KEY=VALUE file next to the exe; never overwrite the
    real environment.  This is how a user may set AI settings without the UI."""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _free_port(start: int = 8000) -> int:
    """The first free port in 8000..8009, so a second double-click also works."""
    for port in range(start, start + 10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((HOST, port))
                return port
            except OSError:
                continue
    raise RuntimeError("ports 8000–8009 are all in use")


def _open_browser(url: str) -> None:
    for _ in range(80):
        try:
            with urllib.request.urlopen(url + "api/v1/system/health", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except Exception:
            time.sleep(0.25)
    print(f"Server is running, but no response yet — open {url} manually.")


def _prepare_data_dir() -> Path:
    explicit = os.environ.get("PHI_DATA_DIR")
    data_dir = Path(explicit).expanduser().resolve() if explicit else (_base_dir() / "data").resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def _migrate(database_url: str) -> None:
    from alembic import command
    from alembic.config import Config

    ini = _resource("alembic.ini")
    if not ini.is_file():  # running from the source checkout rather than the exe
        ini = _base_dir() / "backend" / "alembic.ini"
    migrations = _resource("app/db/migrations")
    if not migrations.is_dir():
        migrations = _base_dir() / "backend" / "app" / "db" / "migrations"
    cfg = Config(str(ini))
    cfg.set_main_option("script_location", str(migrations))
    cfg.attributes["db_url"] = database_url
    command.upgrade(cfg, "head")


def _force_utf8_console() -> None:
    """Chinese paths and messages must print on any console code page."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_console()
    parser = argparse.ArgumentParser(description="Start the PHI desktop app")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--check", action="store_true", help="verify startup and the database migration, then exit")
    args = parser.parse_args(argv)

    data_dir = _prepare_data_dir()
    _load_env_file(_base_dir() / ".env")

    # Settings (pydantic) read the real environment first.  These must be set
    # before the backend is imported.  The database always lives beside the exe
    # (or PHI_DATA_DIR), even if an old .env still says sqlite:///../data/phi.db.
    os.environ["DATABASE_URL"] = "sqlite:///" + (data_dir / "phi.db").as_posix()
    os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    os.environ.setdefault("ENVIRONMENT", "desktop")

    if not getattr(sys, "frozen", False):
        backend = _base_dir() / "backend"
        if backend.is_dir() and str(backend) not in sys.path:
            sys.path.insert(0, str(backend))

    # The runtime AI settings live next to the database, not inside the
    # temporary PyInstaller extraction folder (which disappears on exit).
    import app.ai.runtime_settings as runtime_settings

    runtime_settings.STORE_PATH = data_dir / "ai_settings.json"

    _migrate(os.environ["DATABASE_URL"])

    if args.check:
        import sqlite3

        database = data_dir / "phi.db"
        with sqlite3.connect(str(database)) as connection:
            tables = connection.execute(
                "SELECT count(*) FROM sqlite_master WHERE type='table'"
            ).fetchone()[0]
        print(f"check ok: {database} ({tables} tables)")
        return 0

    from app.main import app
    from fastapi.staticfiles import StaticFiles

    # In the packaged app the built front-end sits beside the bundled backend
    # and is served from the same origin, so no Vite server is needed.
    dist = _resource("frontend_dist")
    if not dist.is_dir():
        dist = _base_dir() / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="phi-frontend")
    else:
        print("Warning: no built front-end found; only the API is available.")

    port = args.port if args.port is not None else _free_port()
    url = f"http://{HOST}:{port}/"

    if not args.no_browser:
        threading.Thread(target=_open_browser, args=(url,), daemon=True).start()

    print("=" * 64)
    print("Personal Health Intelligence")
    print(f"Open: {url}")
    print(f"Data: {data_dir}")
    print("Keep this window open.  Press Ctrl+C (or close it) to stop.")
    print("=" * 64)

    import uvicorn

    uvicorn.run(app, host=HOST, port=port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
