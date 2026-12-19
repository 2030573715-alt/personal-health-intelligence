from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.analytics.scoring.engine import rebuild_scoring
from app.models.daily_metric import DailyMetric


def _add_hrv(session) -> None:
    end = date(2026, 12, 16)
    for offset in range(90, 0, -1):
        session.add(DailyMetric(local_date=end - timedelta(days=29 + offset), metric="hrv_sdnn",
                                value_mean=50.0, sample_count=1, unit="ms", algorithm_version="daily-v1",
                                computed_at=datetime.now(timezone.utc)))
    for offset in range(29, -1, -1):
        session.add(DailyMetric(local_date=end - timedelta(days=offset), metric="hrv_sdnn",
                                value_mean=52.0, sample_count=1, unit="ms", algorithm_version="daily-v1",
                                computed_at=datetime.now(timezone.utc)))
    session.commit()


def test_v3_overview_dimension_factor_and_missing_contract(session, api_client) -> None:
    _add_hrv(session)
    rebuild_scoring(session)
    session.commit()

    overview = api_client.get("/api/v1/v3/assessments/overview")
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["evaluation"]["algorithm_version"] == "3.0.0"
    assert body["evaluation"]["rule_version"] == "factor-rules-3.0.0"
    assert body["evaluation"]["overall_score"] is None  # only recovery valid: 1/4, weight .4 < .60
    assert body["evaluation"]["overall_status"] == "insufficient_data"
    assert len(body["dimensions"]) == 4
    dims = {d["dimension_key"]: d for d in body["dimensions"]}
    assert dims["recovery"]["score"] == 100.0
    assert dims["exercise"]["score"] is None and dims["exercise"]["status"] == "insufficient_data"

    detail = api_client.get("/api/v1/v3/assessments/recovery")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["dimension"]["dimension_key"] == "recovery"
    factors = {f["factor_key"]: f for f in detail_body["factors"]}
    assert factors["hrv_sdnn"]["score"] == 10.0
    assert factors["hrv_sdnn"]["rating"] == "状态很好"
    assert factors["hrv_sdnn"]["baseline"]["center"] == 50.0
    assert factors["hrv_sdnn"]["coverage"]["valid_days"] == 30
    assert factors["sleep_total"]["score"] is None
    assert factors["oxygen_saturation"]["score"] is None
    assert factors["oxygen_saturation"]["included_in_dimension"] is False

    one = api_client.get("/api/v1/v3/assessments/recovery/factors/hrv_sdnn")
    assert one.status_code == 200
    factor = one.json()["factor"]
    assert factor["metric"] == "hrv_sdnn"
    assert factor["anchors"]["method"] == "personal_baseline"
    assert factor["comparison"]["direction"] == "above_baseline"
    assert factor["explanation"]["summary"]

    assert api_client.get("/api/v1/v3/assessments/nope").status_code == 404
    assert api_client.get("/api/v1/v3/assessments/recovery/factors/nope").status_code == 404


def test_v3_aux_endpoints_and_input_validation(session, api_client) -> None:
    _add_hrv(session)
    rebuild_scoring(session)
    session.commit()

    status = api_client.get("/api/v1/v3/dashboard/current-status")
    assert status.status_code == 200
    payload = status.json()
    assert payload["headline"]
    assert payload["evaluation"]["algorithm_version"] == "3.0.0"
    assert len(payload["dimensions"]) == 4
    assert payload["data_notice"]["data_through"] == "2026-12-16"
    assert "top_changes" in payload

    cards = api_client.get("/api/v1/v3/longevity/cards?window=30")
    assert cards.status_code == 200
    assert "groups" in cards.json() and "annual_trends" in cards.json()
    assert api_client.get("/api/v1/v3/longevity/cards?window=all").status_code == 200
    assert api_client.get("/api/v1/v3/longevity/cards?window=2").status_code == 422
    assert api_client.get("/api/v1/v3/insights/highlights?window=90").status_code == 200
    coverage = api_client.get("/api/v1/v3/health-record/coverage")
    assert coverage.status_code == 200 and len(coverage.json()["items"]) == 24
    devices = api_client.get("/api/v1/v3/health-record/devices")
    assert devices.status_code == 200 and "watch_transitions" in devices.json()


def test_v3_endpoints_404_when_no_score_run(api_client) -> None:
    response = api_client.get("/api/v1/v3/assessments/overview")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
