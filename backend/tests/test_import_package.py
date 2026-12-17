from __future__ import annotations

import stat
import zipfile
from pathlib import Path

import pytest

from app.importers.package_inspector import PackageError, extract_zip_safely, prepare_package
from tests.import_fixtures import make_zip, write_mini_package


def test_prepare_directory_inventory(tmp_path: Path) -> None:
    root = write_mini_package(tmp_path)
    prepared = prepare_package(root)
    try:
        assert prepared.source_kind == "directory"
        assert prepared.main_xml.name == "export.xml"
        types = sorted(asset.asset_type for asset in prepared.assets)
        assert types == ["cda_xml", "ecg_csv", "gpx", "healthkit_xml"]
        by_type = {asset.asset_type: asset for asset in prepared.assets}
        assert by_type["ecg_csv"].record_count == 3
        assert by_type["gpx"].record_count == 2
        assert by_type["cda_xml"].record_count is None
        assert prepared.input_file_name == "export.xml"
        assert len(prepared.input_sha256) == 64
    finally:
        prepared.cleanup()


def test_prepare_zip_import_and_cleanup(tmp_path: Path) -> None:
    root = write_mini_package(tmp_path)
    zip_path = make_zip(root, tmp_path / "export.zip")
    prepared = prepare_package(zip_path)
    try:
        assert prepared.source_kind == "zip"
        assert prepared.main_xml.name == "export.xml"
        assert prepared.temp_dir is not None
        assert prepared.temp_dir.exists()
        assert len(prepared.assets) == 4
        temp_dir = prepared.temp_dir
    finally:
        prepared.cleanup()
    assert not temp_dir.exists()


def test_zip_slip_is_rejected(tmp_path: Path) -> None:
    zip_path = tmp_path / "evil.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("../evil.txt", "bad")
    with pytest.raises(PackageError):
        prepare_package(zip_path)
    assert not (tmp_path.parent / "evil.txt").exists()


def test_zip_absolute_path_is_rejected(tmp_path: Path) -> None:
    zip_path = tmp_path / "evil-abs.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("/tmp/evil.txt", "bad")
    with pytest.raises(PackageError):
        prepare_package(zip_path)


def test_zip_symlink_is_rejected(tmp_path: Path) -> None:
    zip_path = tmp_path / "evil-link.zip"
    info = zipfile.ZipInfo("link")
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr(info, "target")
    with pytest.raises(PackageError):
        extract_zip_safely(zip_path, tmp_path / "out")
