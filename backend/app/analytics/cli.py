from __future__ import annotations

import argparse
import json
import sys
import time

from app.analytics.baselines import rebuild_baselines
from app.analytics.daily_metrics import rebuild_daily_metrics
from app.db.session import session_scope


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PHI Phase 4 analytics")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rebuild", help="rebuild daily_metrics and health_baselines")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command != "rebuild":
        return 2
    started = time.time()
    try:
        with session_scope() as session:
            daily = rebuild_daily_metrics(session)
            baselines = rebuild_baselines(session)
    except Exception as exc:
        print(f"ANALYTICS REBUILD FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "status": "completed",
                "elapsed_seconds": round(time.time() - started, 2),
                "daily_total_rows": daily.total_rows,
                "daily_per_metric": daily.per_metric,
                "baseline_total_rows": baselines.total_rows,
                "baseline_sufficient_rows": baselines.sufficient_rows,
                "baseline_insufficient_rows": baselines.insufficient_rows,
                "baseline_per_metric": baselines.per_metric,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
