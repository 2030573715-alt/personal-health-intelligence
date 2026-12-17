from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

MAX_ZIP_FILES = 10_000
MAX_ZIP_UNCOMPRESSED_BYTES = 8 * 1024 * 1024 * 1024


class PackageError(ValueError):
    """Invalid or unsafe Apple Health import package."""


@dataclass(slots=True)
class AssetFile:
    asset_type: str
    path: Path
    file_name: str
    relative_path: str
    file_sha256: str
    file_size_bytes: int
    record_count: int | None = None
    metadata: dict | None = None


@dataclass(slots=True)
class PreparedPackage:
    source_kind: str
    root: Path
    main_xml: Path
    input_file_name: str
    input_sha256: str
    input_size_bytes: int
    assets: list[AssetFile] = field(default_factory=list)
    temp_dir: Path | None = None

    def cleanup(self) -> None:
        if self.temp_dir is not None:
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            self.temp_dir = None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _head_bytes(path: Path, limit: int = 16_384) -> bytes:
    with path.open("rb") as handle:
        return handle.read(limit)


def _is_health_xml(path: Path) -> bool:
    try:
        head = _head_bytes(path)
    except OSError:
        return False
    return b"<HealthData" in head


def _is_cda_xml(path: Path) -> bool:
    try:
        head = _head_bytes(path)
    except OSError:
        return False
    return b"<ClinicalDocument" in head


def _zip_member_target(root: Path, name: str) -> Path:
    if not name or name.startswith("/") or "\\" in name:
        raise PackageError(f"Unsafe ZIP member path: {name!r}")
    pure = PurePosixPath(name)
    if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
        raise PackageError(f"Unsafe ZIP member path: {name!r}")
    target = (root / pure).resolve()
    if not target.is_relative_to(root.resolve()):
        raise PackageError(f"ZIP member escapes extraction root: {name!r}")
    return target


def extract_zip_safely(zip_path: Path, destination: Path) -> Path:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    total_size = 0
    file_count = 0
    with zipfile.ZipFile(zip_path) as archive:
        members = archive.infolist()
        if len(members) > MAX_ZIP_FILES:
            raise PackageError(f"ZIP contains too many files: {len(members)}")
        seen_names: set[str] = set()
        for info in members:
            if info.filename in seen_names:
                raise PackageError(f"Duplicate ZIP member: {info.filename!r}")
            seen_names.add(info.filename)
            mode = info.external_attr >> 16
            if mode and stat.S_ISLNK(mode):
                raise PackageError(f"ZIP symlink is not allowed: {info.filename!r}")
            target = _zip_member_target(destination, info.filename)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            file_count += 1
            total_size += info.file_size
            if total_size > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise PackageError("ZIP uncompressed size exceeds the configured limit")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as sink:
                shutil.copyfileobj(source, sink, length=1024 * 1024)
    if file_count == 0:
        raise PackageError("ZIP contains no files")
    return destination


def find_main_xml(root: Path) -> Path:
    for name in ("导出.xml", "export.xml"):
        candidate = root / name
        if candidate.is_file() and _is_health_xml(candidate):
            return candidate
    for candidate in sorted(root.rglob("*.xml")):
        if candidate.name.lower() == "export_cda.xml":
            continue
        if _is_health_xml(candidate):
            return candidate
    raise PackageError("Apple Health main XML (HealthData) not found")


def _find_cda_xml(root: Path, main_xml: Path) -> Path | None:
    preferred = root / "export_cda.xml"
    if preferred.is_file() and _is_cda_xml(preferred):
        return preferred
    for candidate in sorted(root.rglob("*.xml")):
        if candidate == main_xml:
            continue
        if _is_cda_xml(candidate):
            return candidate
    return None


def _count_ecg_samples(path: Path) -> int | None:
    count = 0
    try:
        with path.open("r", encoding="utf-8-sig", errors="ignore") as handle:
            for line in handle:
                text = line.strip()
                if not text:
                    continue
                try:
                    float(text)
                except ValueError:
                    continue
                count += 1
    except OSError:
        return None
    return count


def _count_gpx_points(path: Path) -> int | None:
    try:
        with path.open("rb") as handle:
            return sum(chunk.count(b"<trkpt") for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""))
    except OSError:
        return None


def _asset(path: Path, asset_type: str, root: Path, record_count: int | None = None) -> AssetFile:
    return AssetFile(
        asset_type=asset_type,
        path=path,
        file_name=path.name,
        relative_path=str(path.relative_to(root)) if path.is_relative_to(root) else path.name,
        file_sha256=sha256_file(path),
        file_size_bytes=path.stat().st_size,
        record_count=record_count,
        metadata={"relative_path": str(path.relative_to(root)) if path.is_relative_to(root) else path.name},
    )


def _build_assets(root: Path, main_xml: Path, source_kind: str) -> list[AssetFile]:
    if source_kind == "xml":
        return [_asset(main_xml, "healthkit_xml", root)]
    assets: list[AssetFile] = [_asset(main_xml, "healthkit_xml", root)]
    cda = _find_cda_xml(root, main_xml)
    if cda is not None:
        assets.append(_asset(cda, "cda_xml", root))
    for path in sorted(root.rglob("*.gpx")):
        assets.append(_asset(path, "gpx", root, record_count=_count_gpx_points(path)))
    for path in sorted(root.rglob("*.csv")):
        if "electrocardiograms" in path.parts:
            assets.append(_asset(path, "ecg_csv", root, record_count=_count_ecg_samples(path)))
    return assets


def prepare_package(source_path: str | os.PathLike[str]) -> PreparedPackage:
    """Prepare a directory, ZIP, or single XML for import (read-only on source)."""

    path = Path(source_path).expanduser().resolve()
    temp_dir: Path | None = None
    try:
        if path.is_dir():
            source_kind = "directory"
            root = path
            main_xml = find_main_xml(root)
            input_file = main_xml
        elif path.is_file() and zipfile.is_zipfile(path):
            source_kind = "zip"
            temp_dir = Path(tempfile.mkdtemp(prefix="phi_import_zip_"))
            root = extract_zip_safely(path, temp_dir)
            main_xml = find_main_xml(root)
            input_file = path
        elif path.is_file():
            source_kind = "xml"
            root = path.parent
            main_xml = path
            if not _is_health_xml(main_xml):
                raise PackageError("XML file does not contain a HealthData root")
            input_file = path
        else:
            raise PackageError(f"Package path does not exist: {path}")

        assets = _build_assets(root, main_xml, source_kind)
        return PreparedPackage(
            source_kind=source_kind,
            root=root,
            main_xml=main_xml,
            input_file_name=input_file.name,
            input_sha256=sha256_file(input_file),
            input_size_bytes=input_file.stat().st_size,
            assets=assets,
            temp_dir=temp_dir,
        )
    except Exception:
        if temp_dir is not None:
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise
