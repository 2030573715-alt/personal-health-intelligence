from __future__ import annotations

from datetime import date, timedelta

from app.analytics.assessments import rebuild_assessments
from tests.analytics_fixtures import add_daily_value

END = date(2026, 12, 31)


def _seed_heart_rate(session_factory) -> None:
    with session_factory() as session:
        start = END - timedelta(days=59)
        for offset in range(60):
            add_daily_value(session, "heart_rate", start + timedelta(days=offset), 60.0)
        session.flush()
        rebuild_assessments(session, end_date=END)
        session.commit()


def test_assessment_endpoints_require_a_built_snapshot(api_client) -> None:
    response = api_client.get("/api/v1/assessments/overview")
    assert response.status_code == 404
    response = api_client.get("/api/v1/metrics/heart_rate/trend")
    assert response.status_code == 404


def test_metrics_trend_dimension_and_overview(session_factory, api_client) -> None:
    _seed_heart_rate(session_factory)

    metrics = api_client.get("/api/v1/metrics")
    assert metrics.status_code == 200
    heart = next(item for item in metrics.json()["items"] if item["key"] == "heart_rate")
    assert heart["direction"] == "lower_is_better"
    assert heart["target_low"] is None

    trend = api_client.get("/api/v1/metrics/heart_rate/trend?window=30")
    assert trend.status_code == 200
    body = trend.json()
    assert body["metric"] == "heart_rate"
    assert body["trend_label"] == "stable"
    assert body["data_sufficiency"] == "sufficient"
    assert body["evidence_json"]["window"] == "30"
    assert body["evidence_json"]["current"]["valid_days"] == 30
    assert len(body["evidence_json"]["current"]["values"]) == 30
    assert body["evidence_json"]["baseline"]["sufficient"] is True
    assert body["rule_version"] == "trend-v1"

    annual = api_client.get("/api/v1/metrics/heart_rate/trend?window=365")
    assert annual.status_code == 200
    assert annual.json()["trend_label"] == "insufficient_data"

    overview = api_client.get("/api/v1/assessments/overview?window=30")
    assert overview.status_code == 200
    data = overview.json()
    assert data["window"] == "30"
    assert data["overall_status"] in {"stable", "attention", "insufficient_data"}
    assert data["overall_status_label"]
    assert data["rule_version"] == "trend-v1"
    assert len(data["dimensions"]) == 5
    assert len(data["metric_results"]) == 24
    assert data["data_quality"]["total_metrics"] == 24
    assert data["data_quality"]["sufficient_metrics"] == 1
    assert len(data["caveats"]) >= 1
    assert all(item["status"] in {"stable", "attention", "insufficient_data"} for item in data["dimensions"])
    assert data["summary"]

    heart_dim = api_client.get("/api/v1/assessments/heart?window=30")
    assert heart_dim.status_code == 200
    hd = heart_dim.json()
    assert hd["dimension"] == "heart"
    assert hd["label"] == "心脏与心率"
    assert len(hd["members"]) == 3
    assert "insufficient_metrics" in hd
    assert hd["evidence_json"]["window"] == "30"

    overall = api_client.get("/api/v1/assessments/overall?window=30")
    assert overall.status_code == 200
    assert overall.json()["dimension"] == "overall"
    assert len(overall.json()["members"]) == 24

    assert api_client.get("/api/v1/assessments/not_a_dimension").status_code == 404
    assert api_client.get("/api/v1/metrics/not_a_metric/trend").status_code == 404
    assert api_client.get("/api/v1/metrics/heart_rate/trend?window=12").status_code == 422
    assert api_client.get("/api/v1/metrics/heart_rate/trend?window=all").status_code == 400
