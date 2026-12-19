"""V3.0 four-dimension read APIs (additive to the V2 legacy endpoints)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.scoring.v3_service import (
    build_coverage,
    build_current_status,
    build_devices,
    build_dimension,
    build_factor,
    build_highlights,
    build_longevity,
    build_overview,
    latest_run,
)
from app.db.session import get_db

router = APIRouter(prefix="/v3", tags=["v3"])
LongevityWindow = Literal["7", "30", "90", "365", "all"]
HighlightWindow = Literal["7", "30", "90", "365"]


def _no_snapshot() -> HTTPException:
    return HTTPException(status_code=404, detail="No V3 score snapshot; run the analytics rebuild")


@router.get("/dashboard/current-status")
def current_status(session: Session = Depends(get_db)) -> dict:
    payload = build_current_status(session)
    if payload is None:
        raise _no_snapshot()
    return payload


@router.get("/assessments/overview")
def overview(session: Session = Depends(get_db)) -> dict:
    payload = build_overview(session)
    if payload is None:
        raise _no_snapshot()
    return payload


@router.get("/assessments/{dimension}")
def dimension(dimension: str, session: Session = Depends(get_db)) -> dict:
    if dimension not in {"recovery", "exercise", "behavior", "stress"}:
        raise HTTPException(status_code=404, detail=f"Unknown V3 dimension: {dimension}")
    payload = build_dimension(session, dimension)
    if payload is None:
        raise _no_snapshot()
    return payload


@router.get("/assessments/{dimension}/factors/{factor}")
def factor(dimension: str, factor: str, session: Session = Depends(get_db)) -> dict:
    if dimension not in {"recovery", "exercise", "behavior", "stress"}:
        raise HTTPException(status_code=404, detail=f"Unknown V3 dimension: {dimension}")
    payload = build_factor(session, dimension, factor)
    if payload is None:
        if latest_run(session) is None:
            raise _no_snapshot()
        raise HTTPException(status_code=404, detail=f"Unknown V3 factor: {factor}")
    return payload


@router.get("/longevity/cards")
def longevity_cards(window: LongevityWindow = Query("90"), session: Session = Depends(get_db)) -> dict:
    payload = build_longevity(session, window)
    if payload is None:
        raise _no_snapshot()
    return payload


@router.get("/insights/highlights")
def highlights(window: HighlightWindow = Query("90"), session: Session = Depends(get_db)) -> dict:
    if latest_run(session) is None:
        raise _no_snapshot()
    return {"window": window, "items": build_highlights(session, window, 3)}


@router.get("/health-record/coverage")
def health_record_coverage(session: Session = Depends(get_db)) -> dict:
    payload = build_coverage(session)
    if payload is None:
        raise _no_snapshot()
    return payload


@router.get("/health-record/devices")
def health_record_devices(session: Session = Depends(get_db)) -> dict:
    payload = build_devices(session)
    if payload is None or latest_run(session) is None:
        raise _no_snapshot()
    return payload
