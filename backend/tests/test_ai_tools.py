from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.ai.tools import (
    SENSITIVE_KEYS,
    TOOL_NAMES,
    HealthToolRegistry,
    ToolError,
    assert_safe_payload,
)
from app.analytics.assessments import rebuild_assessments
from app.analytics.scoring.engine import rebuild_scoring
from tests.analytics_fixtures import add_daily_value

END = date(2026, 12, 31)


def make_registry(session_factory) -> HealthToolRegistry:
    with session_factory() as session:
        start = END - timedelta(days=59)
        for offset in range(60):
            add_daily_value(session, "heart_rate", start + timedelta(days=offset), 60.0)
        session.flush()
        rebuild_assessments(session, end_date=END)
        rebuild_scoring(session)
        session.commit()
        return HealthToolRegistry(session)


def test_tool_allowlist_is_exactly_the_read_only_contract() -> None:
    assert set(TOOL_NAMES) == {
        "get_metric_summary", "compare_periods", "get_health_assessment",
        "get_data_coverage", "get_recent_insights", "list_metrics", "get_v3_scoring",
    }
    assert "execute_sql" not in TOOL_NAMES
    assert "read_file" not in TOOL_NAMES


def test_tool_specs_expose_only_metric_window_and_dimension_arguments(session_factory) -> None:
    registry = make_registry(session_factory)
    specs = registry.tool_specs()
    names = {spec["function"]["name"] for spec in specs}
    assert names == set(TOOL_NAMES)
    get_summary = next(spec for spec in specs if spec["function"]["name"] == "get_metric_summary")
    params = get_summary["function"]["parameters"]
    assert params["additionalProperties"] is False
    assert "metric" in params["properties"]
    assert "window" in params["properties"]
    assert "sql" not in params["properties"]
    assert all("query" not in json for json in [str(spec) for spec in specs])


def test_get_metric_summary_compare_coverage_and_dimension(session_factory) -> None:
    registry = make_registry(session_factory)
    summary = registry.call("get_metric_summary", {"metric": "heart_rate", "window": "30"})
    assert summary["found"] is True
    assert summary["metric"] == "heart_rate"
    assert summary["trend_label"] == "stable"
    assert summary["current_period_value"] == 60.0
    assert summary["current"]["valid_days"] == 30
    assert summary["current"]["coverage_percent"] == 100.0
    assert summary["reference"]["valid_days"] == 30
    assert summary["reference"]["coverage_percent"] == 100.0
    assert summary["reference"]["mean"] == 60.0
    assert summary["reference"]["median"] == 60.0
    assert summary["statistic_definitions"]["current_period_value"].startswith("当前周期中位数")
    assert summary["statistic_definitions"]["current.mean"].endswith("不是中位数")
    assert summary["baseline"]["sufficient"] is True
    assert summary["direction"] == "lower_is_better"
    assert "values" not in summary
    assert "daily_values" not in summary

    compare = registry.call("compare_periods", {"metric": "heart_rate", "window": "30"})
    assert compare["difference_current_minus_reference"] == 0.0
    assert compare["direction_change_z"] is not None

    coverage = registry.call("get_data_coverage", {"metric": "heart_rate", "window": "30"})
    assert coverage["calendar_days"] == 30
    assert coverage["valid_days"] == 30
    assert coverage["coverage_ratio"] == 1.0
    assert coverage["coverage_percent"] == 100.0
    assert coverage["sufficient"] is True

    overall = registry.call("get_health_assessment", {"dimension": "overall", "window": "30"})
    assert overall["found"] is True
    assert overall["dimension"] == "overall"
    assert len(overall["dimensions"]) == 5
    assert len(overall["metric_results"]) == 24
    assert overall["data_quality"]["sufficient_metrics"] == 1

    heart = registry.call("get_health_assessment", {"dimension": "heart", "window": "30"})
    assert heart["found"] is True
    assert heart["dimension"] == "heart"
    assert len(heart["members"]) == 3
    assert "insufficient_metrics" in heart


def test_tool_payloads_have_no_raw_or_sensitive_fields(session_factory) -> None:
    registry = make_registry(session_factory)
    results = [
        registry.call("list_metrics", {}),
        registry.call("get_metric_summary", {"metric": "heart_rate", "window": "30"}),
        registry.call("compare_periods", {"metric": "heart_rate", "window": "30"}),
        registry.call("get_data_coverage", {"metric": "heart_rate", "window": "30"}),
        registry.call("get_health_assessment", {"dimension": "overall", "window": "30"}),
        registry.call("get_recent_insights", {"limit": 5}),
    ]
    for result in results:
        assert_safe_payload(result)
        text = str(result)
        for key in ("metadata_json", "source_asset", "gpx", "ecg", "gps", "source_name", "device_hardware"):
            assert key not in text


@pytest.mark.parametrize(
    ("name", "arguments", "code"),
    [
        ("execute_sql", {"sql": "select * from health_samples"}, "tool_not_allowed"),
        ("read_file", {"path": "/etc/passwd"}, "tool_not_allowed"),
        ("get_metric_summary", {"metric": "heart_rate'; DROP TABLE health_samples;--", "window": "30"}, "tool_invalid_arguments"),
        ("get_metric_summary", {"metric": "heart_rate", "window": "all"}, "tool_invalid_arguments"),
        ("get_metric_summary", {"metric": "heart_rate", "window": "30", "sql": "select 1"}, "tool_invalid_arguments"),
        ("get_health_assessment", {"dimension": "not_a_dimension", "window": "30"}, "tool_invalid_arguments"),
        ("get_recent_insights", {"limit": 1000}, "tool_invalid_arguments"),
        ("list_metrics", {"query": "select 1"}, "tool_invalid_arguments"),
    ],
)
def test_tool_calls_reject_unknown_tools_sql_and_invalid_arguments(session_factory, name, arguments, code) -> None:
    registry = make_registry(session_factory)
    with pytest.raises(ToolError) as exc:
        registry.call(name, arguments)
    assert exc.value.code == code


def test_invalid_tool_calls_do_not_change_data(session_factory) -> None:
    registry = make_registry(session_factory)
    with session_factory() as session:
        before = session.execute(__import__("sqlalchemy").text("select count(*) from health_assessments")).scalar()
    with pytest.raises(ToolError):
        registry.call("execute_sql", {"sql": "DROP TABLE health_assessments"})
    with session_factory() as session:
        after = session.execute(__import__("sqlalchemy").text("select count(*) from health_assessments")).scalar()
    assert after == before


def test_recent_insights_tool_only_returns_successful_saved_rows(session_factory) -> None:
    registry = make_registry(session_factory)
    assert registry.call("get_recent_insights", {"limit": 5})["insights"] == []
    with session_factory() as session:
        from tests.factories import make_insight

        session.add(make_insight(status="success", text="previous summary"))
        session.add(make_insight(status="failed", text=None))
        session.commit()
    result = registry.call("get_recent_insights", {"limit": 5})
    assert len(result["insights"]) == 1
    assert result["insights"][0]["text"] == "previous summary"


def test_get_v3_scoring_exposes_four_dimension_scores_not_raw_data(session_factory) -> None:
    registry = make_registry(session_factory)
    result = registry.call("get_v3_scoring", {"dimension": "overall"})
    assert result["found"] is True
    assert len(result["dimensions"]) == 4
    assert "overall_score" in result["evaluation"]
    assert "overall_rating" in result["evaluation"]
    assert result["evaluation"]["algorithm_version"] == "3.0.0"
    detail = registry.call("get_v3_scoring", {"dimension": "recovery"})
    assert detail["found"] is True and len(detail["factors"]) == 8
    assert detail["factors"][0]["factor_key"] == "sleep_total"
    assert "score" in detail["factors"][0] and "included_in_dimension" in detail["factors"][0]
    with pytest.raises(ToolError):
        registry.call("get_v3_scoring", {"dimension": "not_a_dimension"})
