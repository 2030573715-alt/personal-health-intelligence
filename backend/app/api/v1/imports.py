from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.core.errors import AppError
from app.db.session import get_db, get_session_factory
from app.importers.import_service import ImportFailed, import_package
from app.importers.package_inspector import PackageError
from app.models.import_batch import ImportBatch
from app.repositories import ImportBatchRepository
from app.schemas.imports import ImportBatchList, ImportBatchOut

router = APIRouter(prefix="/imports", tags=["imports"])


def get_import_session_factory() -> sessionmaker[Session]:
    """Dependency seam so tests can inject a migrated temporary database."""

    return get_session_factory()


def _to_out(batch: ImportBatch) -> ImportBatchOut:
    return ImportBatchOut.model_validate(batch)


@router.get("", response_model=ImportBatchList)
def list_imports(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> ImportBatchList:
    repository = ImportBatchRepository(session)
    items = repository.list(limit=limit, offset=offset)
    return ImportBatchList(
        items=[_to_out(item) for item in items],
        total=repository.count(),
        limit=limit,
        offset=offset,
    )


@router.get("/{batch_id}", response_model=ImportBatchOut)
def get_import(batch_id: int, session: Session = Depends(get_db)) -> ImportBatchOut:
    batch = ImportBatchRepository(session).get(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return _to_out(batch)


@router.post(
    "/apple-health",
    response_model=ImportBatchOut,
    status_code=status.HTTP_201_CREATED,
    summary="Import an Apple Health ZIP/XML upload",
)
async def upload_apple_health(
    file: UploadFile = File(...),
    session_factory: sessionmaker[Session] = Depends(get_import_session_factory),
) -> ImportBatchOut:
    """Upload a ZIP/XML and import it synchronously.

    The local 1.28 GB data package is imported through the CLI to avoid a huge
    browser upload; this endpoint implements the compact ZIP/XML upload path.
    """

    safe_name = Path(file.filename or "upload.bin").name
    if not safe_name or safe_name in {".", ".."}:
        raise AppError("invalid_upload", "A valid file name is required", status_code=400)
    temp_dir = Path(tempfile.mkdtemp(prefix="phi_upload_")).resolve()
    upload_path = (temp_dir / safe_name).resolve()
    if not upload_path.is_relative_to(temp_dir):
        raise AppError("invalid_upload", "Invalid upload file name", status_code=400)
    try:
        with upload_path.open("wb") as sink:
            while chunk := await file.read(1024 * 1024):
                sink.write(chunk)
        await file.close()
        try:
            outcome = await run_in_threadpool(
                import_package,
                upload_path,
                session_factory=session_factory,
            )
        except ImportFailed as exc:
            raise AppError(
                "import_failed",
                str(exc),
                status_code=422,
                details={"batch_id": exc.batch_id},
            ) from exc
        except PackageError as exc:
            raise AppError("invalid_package", str(exc), status_code=400) from exc
        with session_factory() as session:
            batch = ImportBatchRepository(session).get(outcome.batch_id)
            if batch is None:  # pragma: no cover - defensive
                raise AppError("import_not_found", "Import batch disappeared", status_code=500)
            batch_response = _to_out(batch)
        return batch_response
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
