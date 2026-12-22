from __future__ import annotations

import json

import pytest

from app.ai.errors import AIError
from app.ai.validation import (
    AIAnswer,
    Claim,
    allowed_numbers,
    parse_answer,
    render_answer,
    requires_data_gaps,
    validate_answer,
)

EVIDENCE = {
    "E1": {
        "found": True,
        "metric": "heart_rate",
        "window": "30",
        "current_period_value": 75.3746,
        "reference_period_value": 74.2595,
        "difference_current_minus_reference": 1.1151,
        "trend_label": "stable",
        "data_sufficiency": "sufficient",
        "current": {"valid_days": 30, "coverage_ratio": 1.0},
        "deviation_robust_z": -0.8738,
        "data_quality": {"total_metrics": 24, "insufficient_metrics": 0},
    }
}


def make_answer(**overrides) -> AIAnswer:
    payload = {
        "summary": {"text": "当前心率中位数 75.4 bpm。", "evidence_ids": ["E1"]},
        "observations": [{"text": "30 天窗口有效 30 天。", "evidence_ids": ["E1"]}],
        "interpretation": [{"text": "这里只作统计描述，不作医学判断。", "evidence_ids": ["E1"]}],
        "suggestions": [{"text": "继续保持规律记录。", "evidence_ids": []}],
        "data_gaps": [],
    }
    payload.update(overrides)
    return AIAnswer.model_validate(payload)


def test_parse_answer_from_json_or_fenced_json() -> None:
    raw = json.dumps(
        {
            "summary": {"text": "x", "evidence_ids": []},
            "observations": [],
            "interpretation": [],
            "suggestions": [],
            "data_gaps": [],
        }
    )
    assert parse_answer(raw).summary.text == "x"
    assert parse_answer("```json\n" + raw + "\n```").summary.text == "x"
    with pytest.raises(AIError) as exc:
        parse_answer("not json at all")
    assert exc.value.code == "ai_invalid_output"


def test_validate_answer_accepts_evidence_numbers_and_rounding() -> None:
    validate_answer(make_answer(), EVIDENCE, require_gaps=False, require_observations=True)
    validate_answer(make_answer(), EVIDENCE, require_gaps=False, require_observations=True)


def test_validate_answer_rejects_fabricated_number() -> None:
    answer = make_answer(summary={"text": "当前心率中位数 99.9 bpm。", "evidence_ids": ["E1"]})
    with pytest.raises(AIError) as exc:
        validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True)
    assert exc.value.code == "ai_invalid_output"


def test_validate_answer_rejects_claim_numbers_without_evidence_id() -> None:
    answer = make_answer(summary={"text": "当前心率中位数 75.4 bpm。", "evidence_ids": []})
    with pytest.raises(AIError):
        validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True)


def test_validate_answer_rejects_unknown_evidence_id() -> None:
    answer = make_answer(summary={"text": "当前心率中位数 75.4 bpm。", "evidence_ids": ["E2"]})
    with pytest.raises(AIError):
        validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True)


def test_validate_answer_requires_data_gaps_when_evidence_is_insufficient() -> None:
    insufficient = {"E1": {"trend_label": "insufficient_data", "data_sufficiency": "insufficient"}}
    answer = AIAnswer(
        summary=Claim(text="数据不足。", evidence_ids=["E1"]),
        observations=[Claim(text="当前窗口不足以判断。", evidence_ids=["E1"])],
    )
    with pytest.raises(AIError):
        validate_answer(answer, insufficient, require_gaps=True, require_observations=True)
    answer = answer.model_copy(update={"data_gaps": ["当前窗口数据不足。"]})
    validate_answer(answer, insufficient, require_gaps=True, require_observations=True)


def test_validate_answer_requires_observations_and_allows_ungrounded_plain_text() -> None:
    answer = AIAnswer(summary=Claim(text="请先指定要查看的指标和窗口。", evidence_ids=[]))
    validate_answer(answer, {}, require_gaps=False, require_observations=False)
    with pytest.raises(AIError):
        validate_answer(answer, {"E1": EVIDENCE["E1"]}, require_gaps=False, require_observations=True)


def test_wording_is_not_judged_but_a_leak_is_still_rejected() -> None:
    """A reply is accepted whatever it says about the reader's health.

    These sentences used to be rejected whole, and the reader was left
    looking at an error instead of the answer. Whether such a sentence is
    right is the reader's to judge.
    """
    for text in ("这可能诊断为某种疾病。", "该指标导致心率升高。", "结果证明了因果关系。", "该差异在统计学上不显著。"):
        answer = make_answer(summary={"text": text, "evidence_ids": ["E1"]})
        validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True)

    # what is still refused is the reader's raw data and the backend's key
    for text in ("<?xml", "<HealthData>", "-----BEGIN PRIVATE KEY-----"):
        answer = make_answer(summary={"text": text, "evidence_ids": []})
        with pytest.raises(AIError) as exc:
            validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True)
        assert exc.value.code == "ai_safety_rejected"

    answer = make_answer(summary={"text": "密钥 unit-test-key", "evidence_ids": []})
    with pytest.raises(AIError) as exc:
        validate_answer(answer, EVIDENCE, require_gaps=False, require_observations=True, secret_values=["unit-test-key"])
    assert exc.value.code == "ai_safety_rejected"


def test_allowed_numbers_accept_rounding_and_absolute_deviation() -> None:
    numbers = allowed_numbers({"v": -0.8738, "window": "30"})
    assert 0.87 in numbers
    assert 0.8738 in numbers
    assert 30.0 in numbers


def test_requires_data_gaps_detects_insufficient_overview() -> None:
    assert requires_data_gaps({"data_quality": {"insufficient_metrics": 6}})
    assert requires_data_gaps({"trend_label": "insufficient_data"})
    assert requires_data_gaps({"dimension": {"data_sufficiency": "partial"}})
    assert not requires_data_gaps(EVIDENCE)


def test_render_answer_distinguishes_sections_and_adds_fixed_caveat() -> None:
    text = render_answer(make_answer())
    assert "摘要" in text
    assert "观察到的数据" in text
    assert "AI 的解释" in text
    assert "可尝试的生活方式建议" in text
    assert "[E1]" in text
    assert "不构成医疗建议" in text
    assert "是否成立请自行判断" in text
