from __future__ import annotations

import argparse
import json
import sys
import time

from app.analytics.assessments import rebuild_assessments
from app.analytics.baselines import rebuild_baselines
from app.analytics.daily_metrics import rebuild_daily_metrics
from app.analytics.scoring.engine import rebuild_scoring
from app.db.session import session_scope


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PHI analytics")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rebuild", help="rebuild daily_metrics, health_baselines and health_assessments")
    sub.add_parser("assess", help="rebuild trend assessments and dimension summaries only")
    sub.add_parser("score", help="rebuild the V3.0 four-dimension scoring snapshot")
    return parser


def _assessment_payload(result) -> dict:
    return {
        "assessment_total_rows": result.total_rows,
        "assessment_metric_rows": result.metric_rows,
        "assessment_dimension_rows": result.dimension_rows,
        "assessment_overall_rows": result.overall_rows,
        "assessment_per_window": result.per_window,
    }


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    started = time.time()
    try:
        if args.command == "rebuild":
            with session_scope() as session:
                daily = rebuild_daily_metrics(session)
                baselines = rebuild_baselines(session)
                assessments = rebuild_assessments(session)
                scoring = rebuild_scoring(session)
            payload = {
                "status": "completed",
                "elapsed_seconds": round(time.time() - started, 2),
                "daily_total_rows": daily.total_rows,
                "daily_per_metric": daily.per_metric,
                "baseline_total_rows": baselines.total_rows,
                "baseline_sufficient_rows": baselines.sufficient_rows,
                "baseline_insufficient_rows": baselines.insufficient_rows,
                "baseline_per_metric": baselines.per_metric,
                **_assessment_payload(assessments),
                "scoring": scoring,
            }
        elif args.command == "assess":
            with session_scope() as session:
                assessments = rebuild_assessments(session)
            payload = {
                "status": "completed",
                "elapsed_seconds": round(time.time() - started, 2),
                **_assessment_payload(assessments),
            }
        elif args.command == "score":
            with session_scope() as session:
                scoring = rebuild_scoring(session)
            payload = {
                "status": "completed",
                "elapsed_seconds": round(time.time() - started, 2),
                "scoring": scoring,
            }
        else:
            return 2
    except Exception as exc:
        print(f"ANALYTICS {args.command.upper()} FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
