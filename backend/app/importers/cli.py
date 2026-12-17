from __future__ import annotations

import argparse
import json
import sys

from app.importers.import_service import ImportFailed, import_package


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PHI Apple Health importer")
    sub = parser.add_subparsers(dest="command", required=True)
    importer = sub.add_parser("import", help="import an Apple Health directory, ZIP, or XML")
    importer.add_argument("path", help="Directory / ZIP / XML path")
    importer.add_argument("--chunk-size", type=int, default=5000)
    importer.add_argument("--skip-assets", action="store_true", help="Do not index ECG/GPX/CDA/XML assets")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command != "import":
        return 2
    try:
        outcome = import_package(
            args.path,
            chunk_size=args.chunk_size,
            index_assets=not args.skip_assets,
        )
    except ImportFailed as exc:
        print(f"IMPORT FAILED (batch_id={exc.batch_id}): {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"IMPORT FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"batch_id": outcome.batch_id, "status": outcome.status, "summary": outcome.summary}, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
