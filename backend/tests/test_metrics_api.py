from __future__ import annotations

from datetime import date, timedelta

from app.analytics.baselines import rebuild_baselines
from app.analytics.queries import get_series
from tests.factories import make_daily_metric


def _seed_60_days(session_factory) -> None:
    with session_factory() as session:
        for index in range(60):
            session.add(
                make_daily_metric(
                    metric="heart_rate",
                    local_date=date(2026, 11, 1) + timedelta(days=index),
                    value_mean=60.0 + index,
                    sample_count=10,
                    algorithm_version="daily-v1",
                )
            )
        session.flush()
        rebuild_baselines(session)
        session.commit()


def test_metrics_list_and_series_coverage(session_factory, api_client) -> None:
    _seed_60_days(session_factory)

    listing = api_client.get("/api/v1/metrics")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 24
    hr = next(item for item in body["items"] if item["key"] == "heart_rate")
    assert hr["available"] is True
    assert hr["valid_days"] == 60
    assert hr["is_core"] is True
    assert hr["minimum_valid_days"]["7"] == 4
    assert hr["minimum_valid_days"]["30"] == 15
    assert hr["minimum_valid_days"]["all"] == 30

    thirty = api_client.get("/api/v1/metrics/heart_rate/series?window=30")
    assert thirty.status_code == 200
    data = thirty.json()
    assert data["window"] == "30"
    assert data["calendar_days"] == 30
    assert data["valid_days"] == 30
    assert data["coverage_ratio"] == 1.0
    assert data["sufficient"] is True
    assert len(data["points"]) == 30
    assert data["points"][0]["local_date"] == "2026-12-01"
    assert data["points"][0]["value"] == data["points"][0]["value_mean"]
    assert data["points"][-1]["value"] == 119.0
    assert data["points"][0]["algorithm_version"] == "daily-v1"

    ninety = api_client.get("/api/v1/metrics/heart_rate/series?window=90")
    assert ninety.status_code == 200
    data90 = ninety.json()
    assert data90["calendar_days"] == 90
    assert data90["valid_days"] == 60
    assert data90["coverage_ratio"] == 60 / 90
    assert data90["sufficient"] is True
    assert len(data90["points"]) == 60

    all_history = api_client.get("/api/v1/metrics/heart_rate/series?window=all")
    assert all_history.status_code == 200
    assert all_history.json()["valid_days"] == 60

    # The 365-day window has only 60 valid days (minimum 180): still returns
    # honest coverage but sufficient=false. No zeros are inserted.
    annual = api_client.get("/api/v1/metrics/heart_rate/series?window=365")
    assert annual.status_code == 200
    assert annual.json()["valid_days"] == 60
    assert annual.json()["sufficient"] is False
    assert len(annual.json()["points"]) == 60

    baselines = api_client.get("/api/v1/metrics/heart_rate/baselines")
    assert baselines.status_code == 200
    items = baselines.json()["items"]
    assert [item["window"] for item in items] == ["30", "90", "365", "all"]
    assert [item["sufficient"] for item in items] == [True, True, False, True]
    assert items[0]["center_value"] == 104.5
    assert items[-1]["center_value"] == 89.5
    assert items[-1]["window_days"] == 60

    unknown = api_client.get("/api/v1/metrics/not_a_metric/series")
    assert unknown.status_code == 404
    invalid_window = api_client.get("/api/v1/metrics/heart_rate/series?window=12")
    assert invalid_window.status_code == 422
    assert invalid_window.json()["error"]["code"] == "validation_error"


def test_series_missing_days_are_not_zero(session_factory, api_client) -> None:
    with session_factory() as session:
        for index in range(15):
            session.add(
                make_daily_metric(
                    metric="heart_rate",
                    local_date=date(2026, 11, 1) + timedelta(days=2 * index),
                    value_mean=60.0,
                    sample_count=2,
                )
            )
        session.commit()
    with session_factory() as session:
        series = get_series(session, "heart_rate", "30", end_date=date(2026, 11, 29))
    assert series is not None
    assert series.calendar_days == 30
    assert series.valid_days == 15
    assert series.coverage_ratio == 0.5
    assert series.points[0].local_date == date(2026, 11, 1)
    assert len(series.points) == 15
    assert all(point.value_mean is not None for point in series.points)

    response = api_client.get(
        "/api/v1/metrics/heart_rate/series?window=30&end_date=2026-11-29"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["valid_days"] == 15
    assert data["calendar_days"] == 30
    assert data["coverage_ratio"] == 0.5
    assert len(data["points"]) == 15
    assert "2026-11-02" not in {point["local_date"] for point in data["points"]}

    missing_metric = api_client.get("/api/v1/metrics/vo2max/series")
    assert missing_metric.status_code == 404
    empty_baselines = api_client.get("/api/v1/metrics/vo2max/baselines")
    assert empty_baselines.status_code == 200
    assert empty_baselines.json()["items"] == []
