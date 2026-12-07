from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from fetcher import (
    RAW_EXPORTS_DIR,
    STATE_FILE,
    fetch_submissions,
    load_new_problems,
    load_state,
    mark_problems_exported,
    reset_state,
)
from pdf_builder import build_revision_pdf, resolve_output_path

EXPORT_SCRIPT_FILE = Path("export_leetcode.js")
_SKIP_SLUGS_RE = re.compile(
    r"^const\s+SKIP_SLUGS\s*=\s*new\s+Set\(\[.*?\]\);",
    re.MULTILINE | re.DOTALL,
)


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
    parser.add_argument(
        "--copy-script",
        action="store_true",
        help="Copy the updated export_leetcode.js script to the clipboard.",
    )
    return parser.parse_args(argv)


def sync_skip_slugs(
    export_script: Path = EXPORT_SCRIPT_FILE,
    state_file: Path = STATE_FILE,
) -> int:
    """Update const SKIP_SLUGS in export_leetcode.js from exported_state.json."""
    if not export_script.exists():
        return 0

    exported_state = load_state(state_file)
    slugs = sorted(
        {
            str(entry.get("title_slug") or key).strip()
            for key, entry in exported_state.items()
            if isinstance(entry, dict) and str(entry.get("title_slug") or key).strip()
        }
        | {
            str(key).strip()
            for key, entry in exported_state.items()
            if not isinstance(entry, dict) and str(key).strip()
        }
    )

    content = export_script.read_text(encoding="utf-8")
    replacement = f"const SKIP_SLUGS = new Set({json.dumps(slugs)});"
    updated, count = _SKIP_SLUGS_RE.subn(replacement, content, count=1)
    if count == 0:
        raise RuntimeError(
            f"Could not find 'const SKIP_SLUGS = new Set([...]);' in {export_script}."
        )
    if updated != content:
        export_script.write_text(updated, encoding="utf-8")
    return len(slugs)


def copy_to_clipboard(text: str) -> bool:
    """Copy text to the system clipboard using cross-platform utilities or tkinter."""
    if os.name == "nt" and shutil.which("clip"):
        subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True)
        return True

    if sys.platform == "darwin" and shutil.which("pbcopy"):
        subprocess.run(["pbcopy"], input=text, text=True, encoding="utf-8", check=True)
        return True

    for cmd in (
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
    ):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, input=text, text=True, encoding="utf-8", check=True)
            return True

    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.destroy()
        return True
    except Exception:
        return False


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    dump_exists = (RAW_EXPORTS_DIR / "submissions_dump.json").exists()

    if dump_exists or not args.copy_script:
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
        else:
            output_pdf = build_revision_pdf(
                new_problems,
                output_mode=args.output_mode,
                difficulty=args.difficulty,
            )
            mark_problems_exported(new_problems, state_file=STATE_FILE)
            print(f"Exported {len(new_problems)} new problem(s) to {output_pdf}")

    try:
        slug_count = sync_skip_slugs(
            export_script=EXPORT_SCRIPT_FILE,
            state_file=STATE_FILE,
        )
        if EXPORT_SCRIPT_FILE.exists():
            print(
                f"Updated {EXPORT_SCRIPT_FILE} SKIP_SLUGS with {slug_count} exported slug(s)."
            )
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.copy_script:
        if not EXPORT_SCRIPT_FILE.exists():
            print(f"Error: {EXPORT_SCRIPT_FILE} not found.", file=sys.stderr)
            return 1
        script_text = EXPORT_SCRIPT_FILE.read_text(encoding="utf-8")
        if copy_to_clipboard(script_text):
            print(
                f"Copied {EXPORT_SCRIPT_FILE} to clipboard - paste (Ctrl+V) in browser DevTools Console."
            )
        else:
            print(
                f"Warning: Could not access system clipboard. Copy {EXPORT_SCRIPT_FILE} manually.",
                file=sys.stderr,
            )
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
