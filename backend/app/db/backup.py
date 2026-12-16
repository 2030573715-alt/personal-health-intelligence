from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from sqlalchemy.engine import make_url


def sqlite_path_from_url(database_url: str) -> Path:
    """Resolve a file-backed SQLite SQLAlchemy URL to a Path."""

    url = make_url(database_url)
    if not url.drivername.startswith("sqlite"):
        raise ValueError("backup/restore currently supports SQLite file databases only")
    if not url.database or url.database == ":memory:":
        raise ValueError("backup/restore requires a file-backed SQLite database")
    return Path(url.database).expanduser()


def _integrity_check(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        row = connection.execute("PRAGMA integrity_check").fetchone()
    finally:
        connection.close()
    if row is None or row[0] != "ok":
        raise ValueError(f"SQLite integrity check failed for {path}: {row}")


def backup_database(database_url: str, destination: str | Path) -> Path:
    """Create a consistent SQLite backup using the online backup API.

    Do not copy a live WAL-mode database file with a plain `cp`; use this
    function (or `sqlite3 db ".backup target"`) while the service is running.
    """

    source_path = sqlite_path_from_url(database_url)
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    destination_path = Path(destination).expanduser()
    destination_path.parent.mkdir(parents=True, exist_ok=True)

    source = sqlite3.connect(source_path)
    target = sqlite3.connect(destination_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    _integrity_check(destination_path)
    return destination_path


def restore_database(backup_path: str | Path, database_url: str) -> Path:
    """Restore a backup into the target SQLite file (stop the service first)."""

    source_path = Path(backup_path).expanduser()
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    _integrity_check(source_path)
    target_path = sqlite_path_from_url(database_url)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    source = sqlite3.connect(source_path)
    target = sqlite3.connect(target_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    _integrity_check(target_path)
    return target_path


def _main() -> None:
    parser = argparse.ArgumentParser(description="Backup/restore the PHI SQLite database")
    sub = parser.add_subparsers(dest="command", required=True)
    backup = sub.add_parser("backup")
    backup.add_argument("database_url")
    backup.add_argument("destination")
    restore = sub.add_parser("restore")
    restore.add_argument("backup_path")
    restore.add_argument("database_url")
    args = parser.parse_args()
    if args.command == "backup":
        print(backup_database(args.database_url, args.destination))
    else:
        print(restore_database(args.backup_path, args.database_url))


if __name__ == "__main__":
    _main()
