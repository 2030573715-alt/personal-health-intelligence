"""Explicit analytics rebuild endpoint (used by the Profile page button)."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.analytics.rebuild import rebuild_analytics
from app.db.session import get_db

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.post("/rebuild")
def rebuild_analytics_endpoint(session: Session = Depends(get_db)) -> dict:
    """Recompute daily metrics, baselines, assessments and V3 scoring.

    The session dependency is synchronous so FastAPI runs this route in its
    thread pool; on the real data the complete rebuild takes single-digit
    seconds.  No health data is modified, only deterministic derived rows.
    """

    started = time.time()
    result = rebuild_analytics(session)
    session.commit()
    result["elapsed_seconds"] = round(time.time() - started, 2)
    return result
