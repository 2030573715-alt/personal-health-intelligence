from __future__ import annotations

import json
from datetime import date, timedelta

from app.ai.client import ChatResult
from app.analytics.assessments import rebuild_assessments
from app.analytics.scoring.engine import rebuild_scoring
from app.core.config import Settings
from tests.analytics_fixtures import add_daily_value

END = date(2028, 1, 31)


class SequenceProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def complete(self, messages, *, tools=None, max_tokens=800, temperature=0.2):
        self.calls.append({"messages": messages, "tools": tools, "max_tokens": max_tokens})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def make_ai_settings() -> Settings:
    return Settings(
        _env_file=None,
        ai_enabled=True,
        zhipu_api_key="unit-test-key",
        zhipu_model="fake-model",
    )


def seed_heart_rate(session_factory) -> None:
    with session_factory() as session:
        start = END - timedelta(days=59)
        for offset in range(60):
            add_daily_value(session, "heart_rate", start + timedelta(days=offset), 60.0)
        session.flush()
        rebuild_assessments(session, end_date=END)
        rebuild_scoring(session)
        session.commit()


def answer_json(*, summary: str, evidence_id: str = "E1", data_gaps: list[str] | None = None) -> str:
    return json.dumps(
        {
            "summary": {"text": summary, "evidence_ids": [evidence_id]},
            "observations": [{"text": "该指标在当前窗口的数据充分性见证据。", "evidence_ids": [evidence_id]}],
            "interpretation": [],
            "suggestions": [{"text": "继续保持规律记录。", "evidence_ids": []}],
            "data_gaps": data_gaps or [],
        },
        ensure_ascii=False,
    )
