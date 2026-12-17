from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from tests.factories import make_batch, make_sample

SHANGHAI = ZoneInfo("Asia/Shanghai")


def local_utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=SHANGHAI).astimezone(timezone.utc)


def add_sample(
    session: Session,
    batch_id: int,
    label: str,
    sample_type: str,
    *,
    start_utc: datetime,
    end_utc: datetime,
    value_numeric: float | None = None,
    value_text: str | None = None,
    source_name: str = "Test Watch",
    device_name: str | None = "Apple Watch",
    unit: str | None = None,
    original_unit: str | None = None,
    local_date: date | None = None,
):
    sample = make_sample(
        batch_id,
        label=label,
        sample_type=sample_type,
        value_numeric=value_numeric,
        value_text=value_text,
        unit=unit,
        original_unit=original_unit,
        start_time_utc=start_utc,
        end_time_utc=end_utc,
        local_date=local_date or start_utc.astimezone(SHANGHAI).date(),
        source_name=source_name,
        device_name=device_name,
        original_tz_offset_minutes=480,
    )
    session.add(sample)
    return sample


def make_analytics_batch(session: Session, label: str = "analytics-batch") -> int:
    return make_batch(session, label=label)
