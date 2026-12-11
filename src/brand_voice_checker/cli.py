"""Command-line interface for Brand Voice Checker."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from brand_voice_checker.analyzer import BrandVoiceAnalyzer
from brand_voice_checker.schemas import StyleGuide, export_report_json_schema


DEFAULT_GUIDE_PATH = Path(__file__).resolve().parents[2] / "examples" / "kestrel_style_guide.json"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brand-voice-checker",
        description="Check marketing copy against a supplied brand style guide.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check_cmd = sub.add_parser("check", help="Evaluate copy against a style guide.")
    copy_group = check_cmd.add_mutually_exclusive_group(required=True)
    copy_group.add_argument("--copy", type=str, help="Inline copy text to evaluate.")
    copy_group.add_argument("--copy-file", type=Path, help="Path to a text file containing copy.")
    check_cmd.add_argument(
        "--guide",
        type=Path,
        default=DEFAULT_GUIDE_PATH,
        help="Path to JSON style guide (defaults to Kestrel Outdoor).",
    )
    check_cmd.add_argument(
        "--backend",
        choices=["local", "llm"],
        default="local",
        help="Execution backend (default: local).",
    )

    serve_cmd = sub.add_parser("serve", help="Start the FastAPI web UI and JSON API.")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)

    schema_cmd = sub.add_parser("export-schema", help="Write BrandVoiceReport JSON Schema to file.")
    schema_cmd.add_argument(
        "--out",
        type=Path,
        default=Path("schemas/brand_voice_report.schema.json"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        uvicorn.run("brand_voice_checker.api:app", host=args.host, port=args.port)
        return 0

    if args.command == "export-schema":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(export_report_json_schema(), indent=2), encoding="utf-8")
        print(f"Wrote schema to {args.out}")
        return 0

    if args.command == "check":
        copy_text = args.copy if args.copy is not None else args.copy_file.read_text(encoding="utf-8")
        guide_data = json.loads(args.guide.read_text(encoding="utf-8"))
        analyzer = BrandVoiceAnalyzer()
        try:
            guide = StyleGuide.model_validate(guide_data)
            report = analyzer.check(copy_text=copy_text, style_guide=guide, backend=args.backend)
        except Exception:  # noqa: BLE001
            report = analyzer.check_raw_payload(
                {"copy_text": copy_text, "style_guide": guide_data, "backend": args.backend}
            )
        print(report.model_dump_json(indent=2))
        return 0 if report.status in ("ok", "uncertain") else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
