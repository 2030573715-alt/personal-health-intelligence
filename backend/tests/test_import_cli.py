from __future__ import annotations

from pathlib import Path

from app.importers import cli
from tests.import_fixtures import write_mini_package


def test_cli_import_directory(tmp_path: Path, session_factory, capsys, monkeypatch) -> None:
    root = write_mini_package(tmp_path)
    from app.importers.import_service import import_package as real_import

    def injected(path, **kwargs):
        return real_import(path, session_factory=session_factory, **kwargs)

    monkeypatch.setattr(cli, "import_package", injected)
    exit_code = cli.main(["import", str(root)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"status": "completed"' in captured.out
    assert '"records_inserted": 4' in captured.out
