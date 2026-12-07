from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fetcher import (
    RAW_EXPORTS_DIR,
    STATE_FILE,
    fetch_submissions,
    load_new_problems,
    mark_problems_exported,
    reset_state,
)
from pdf_builder import build_revision_pdf, resolve_output_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export accepted LeetCode solutions into a syntax-highlighted revision PDF."
    )
    parser.add_argument(
        "--difficulty",
        type=str.lower,
        choices=["all", "easy", "medium", "hard"],
        default="all",
        help="Filter newly solved problems by difficulty (default: all).",
    )
    parser.add_argument(
        "--output-mode",
        type=str.lower,
        choices=["append", "batch"],
        default="append",
        help="Append to leetcode_revision.pdf or write revision_YYYYMMDD.pdf (default: append).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset exported state for the selected difficulty and rebuild its PDF from scratch.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    print("Loading submissions from ./raw_exports/submissions_dump.json ...")
    try:
        fetch_submissions(raw_exports_dir=RAW_EXPORTS_DIR)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.reset:
        target_pdf = resolve_output_path(
            output_mode=args.output_mode,
            difficulty=args.difficulty,
        )
        if target_pdf.exists():
            target_pdf.unlink()
        reset_state(difficulty=args.difficulty, state_file=STATE_FILE)

    new_problems = load_new_problems(
        raw_exports_dir=RAW_EXPORTS_DIR,
        state_file=STATE_FILE,
        difficulty=args.difficulty,
    )
    if not new_problems:
        print(f"No new {args.difficulty} problems found to export.")
        return 0

    output_pdf = build_revision_pdf(
        new_problems,
        output_mode=args.output_mode,
        difficulty=args.difficulty,
    )
    mark_problems_exported(new_problems, state_file=STATE_FILE)

    print(f"Exported {len(new_problems)} new problem(s) to {output_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
