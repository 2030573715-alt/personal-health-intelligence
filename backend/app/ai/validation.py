"""Structured output parsing, numeric grounding and safety validation."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.ai.errors import AIError, INVALID_OUTPUT_MESSAGE, SAFETY_MESSAGE

AI_DISCLAIMER = (
    "本内容基于后端结构化统计并由 AI 辅助生成，仅用于个人健康数据回顾，"
    "不构成医疗建议；如持续不适，请咨询专业人士。"
)
AI_CAUSAL_NOTE = "以上为统计描述，不推断因果关系。"


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=1000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("evidence_ids")
    @classmethod
    def evidence_ids_shape(cls, value: list[str]) -> list[str]:
        if any(not re.fullmatch(r"E\d+", item) for item in value):
            raise ValueError("evidence ids must look like E1, E2, ...")
        return value


class AIAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: Claim
    observations: list[Claim] = Field(default_factory=list, max_length=8)
    interpretation: list[Claim] = Field(default_factory=list, max_length=8)
    suggestions: list[Claim] = Field(default_factory=list, max_length=8)
    data_gaps: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("data_gaps")
    @classmethod
    def data_gaps_lengths(cls, value: list[str]) -> list[str]:
        if any(len(item) > 500 for item in value):
            raise ValueError("data_gaps item too long")
        return value


NUMBER_RE = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")
CITATION_RE = re.compile(r"\[?E\d+\]?", re.IGNORECASE)
BANNED_DIAGNOSTIC_TERMS = (
    "诊断", "确诊", "患有", "疾病", "病因", "治疗", "用药", "服药", "停药",
    "剂量", "处方", "手术", "治愈", "癌", "糖尿病", "高血压", "心脏病",
)
BANNED_CAUSAL_TERMS = ("导致", "引起", "造成", "归因于", "证明了", "证明是")
BANNED_OVERCLAIM_TERMS = (
    "统计学上显著", "统计学上不显著", "统计学显著", "统计学不显著",
    "统计上显著", "统计上不显著", "统计显著", "统计不显著", "显著差异", "显著性",
)
BANNED_RAW_MARKERS = ("<HealthData", "<?xml", "-----BEGIN", "BEGIN PRIVATE KEY")


def _extract_json(content: str | dict) -> dict:
    if isinstance(content, dict):
        return content
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502, retryable=False)
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502, retryable=False) from exc
    if not isinstance(payload, dict):
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502, retryable=False)
    return payload


def parse_answer(content: str | dict) -> AIAnswer:
    try:
        return AIAnswer.model_validate(_extract_json(content))
    except ValidationError as exc:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502, retryable=False) from exc


def _number_forms(value: float) -> set[float]:
    forms = {float(value), abs(float(value))}
    # Allow ordinary presentation rounding (not unit conversion).
    for digits in (0, 1, 2, 3, 4):
        forms.add(round(float(value), digits))
        forms.add(round(abs(float(value)), digits))
    return forms


def allowed_numbers(payload: Any) -> set[float]:
    """Numbers present in evidence (plus list lengths as count evidence)."""

    result: set[float] = {0.0, 1.0, 2.0, 3.0}
    if isinstance(payload, (int, float)) and not isinstance(payload, bool):
        result |= _number_forms(float(payload))
    elif isinstance(payload, str):
        for match in NUMBER_RE.findall(CITATION_RE.sub(" ", payload)):
            try:
                result |= _number_forms(float(match.replace(",", "")))
            except ValueError:
                pass
    elif isinstance(payload, dict):
        result.add(float(len(payload)))
        for value in payload.values():
            result |= allowed_numbers(value)
    elif isinstance(payload, list):
        result.add(float(len(payload)))
        for item in payload:
            result |= allowed_numbers(item)
    return result


def _numbers_in_text(text: str) -> set[float]:
    text = CITATION_RE.sub(" ", text)
    result: set[float] = set()
    for match in NUMBER_RE.findall(text):
        try:
            result.add(float(match.replace(",", "")))
        except ValueError:
            pass
    return result


def _check_numbers(text: str, evidence_ids: Iterable[str], evidence: dict[str, Any]) -> set[float]:
    numbers = _numbers_in_text(text)
    if not numbers:
        return numbers
    referenced = list(evidence_ids)
    if not referenced:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502)
    allowed: set[float] = set()
    for evidence_id in referenced:
        allowed |= allowed_numbers(evidence[evidence_id])
    unmatched = {number for number in numbers if not any(abs(number - allowed_number) < 0.005 for allowed_number in allowed)}
    if unmatched:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502)
    return numbers


def _safety_scan(text: str, secret_values: Iterable[str] = ()) -> None:
    for token in BANNED_DIAGNOSTIC_TERMS:
        if token in text:
            raise AIError("ai_safety_rejected", SAFETY_MESSAGE, status_code=422)
    for token in BANNED_CAUSAL_TERMS:
        if token in text:
            raise AIError("ai_safety_rejected", SAFETY_MESSAGE, status_code=422)
    for token in BANNED_OVERCLAIM_TERMS:
        if token in text:
            raise AIError("ai_safety_rejected", SAFETY_MESSAGE, status_code=422)
    for token in BANNED_RAW_MARKERS:
        if token in text:
            raise AIError("ai_safety_rejected", SAFETY_MESSAGE, status_code=422)
    for secret in secret_values:
        if secret and secret in text:
            raise AIError("ai_safety_rejected", SAFETY_MESSAGE, status_code=422)


def _claims(answer: AIAnswer) -> list[Claim]:
    return [answer.summary, *answer.observations, *answer.interpretation, *answer.suggestions]


def validate_answer(
    answer: AIAnswer,
    evidence: dict[str, Any],
    *,
    require_gaps: bool,
    require_observations: bool,
    secret_values: Iterable[str] = (),
) -> None:
    """Reject ungrounded numbers, unknown evidence refs, gaps and unsafe text."""

    known_ids = set(evidence)
    for claim in _claims(answer):
        for evidence_id in claim.evidence_ids:
            if evidence_id not in known_ids:
                raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502)
        _check_numbers(claim.text, claim.evidence_ids, evidence)
    for gap in answer.data_gaps:
        # Data gaps can mention counts/dates that exist anywhere in the evidence pack.
        _check_numbers(gap, list(known_ids), evidence)

    all_text = "\n".join(
        [claim.text for claim in _claims(answer)] + list(answer.data_gaps)
    )
    _safety_scan(all_text, secret_values)

    if require_gaps and not answer.data_gaps:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502)
    if require_observations and not answer.observations:
        raise AIError("ai_invalid_output", INVALID_OUTPUT_MESSAGE, status_code=502)


def requires_data_gaps(evidence: dict[str, Any]) -> bool:
    """Best-effort check that evidence contains an insufficient/partial signal."""

    def visit(value: Any) -> bool:
        if isinstance(value, dict):
            if value.get("found") is False:
                return True
            if value.get("trend_label") == "insufficient_data":
                return True
            if value.get("data_sufficiency") in {"insufficient", "partial"}:
                return True
            if value.get("insufficient_metrics"):
                return True
            if value.get("sufficient") is False:
                return True
            if isinstance(value.get("data_quality"), dict) and value["data_quality"].get("insufficient_metrics", 0) > 0:
                return True
            data_sufficiency = value.get("data_sufficiency")
            if isinstance(data_sufficiency, dict) and data_sufficiency.get("sufficient") is False:
                return True
            return any(visit(child) for child in value.values())
        if isinstance(value, list):
            return any(visit(item) for item in value)
        return False

    return visit(evidence)


def _citation(claim: Claim) -> str:
    if not claim.evidence_ids:
        return ""
    return " " + "".join(f"[{evidence_id}]" for evidence_id in dict.fromkeys(claim.evidence_ids))


def render_answer(answer: AIAnswer) -> str:
    lines: list[str] = []
    lines.append("摘要")
    lines.append(f"{answer.summary.text}{_citation(answer.summary)}")
    if answer.observations:
        lines.append("")
        lines.append("观察到的数据")
        lines.extend(f"- {claim.text}{_citation(claim)}" for claim in answer.observations)
    if answer.interpretation:
        lines.append("")
        lines.append("可能解释（统计描述，不推断因果）")
        lines.extend(f"- {claim.text}{_citation(claim)}" for claim in answer.interpretation)
    if answer.suggestions:
        lines.append("")
        lines.append("可尝试的生活方式建议")
        lines.extend(f"- {claim.text}{_citation(claim)}" for claim in answer.suggestions)
    if answer.data_gaps:
        lines.append("")
        lines.append("数据不足")
        lines.extend(f"- {gap}" for gap in answer.data_gaps)
    lines.append("")
    lines.append(AI_CAUSAL_NOTE)
    lines.append(AI_DISCLAIMER)
    return "\n".join(lines)
