from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

RAW_EXPORTS_DIR = Path("raw_exports")
SUBMISSIONS_DUMP_FILE = RAW_EXPORTS_DIR / "submissions_dump.json"
STATE_FILE = Path("exported_state.json")

_LANG_TO_EXT: Dict[str, str] = {
    "python": ".py",
    "python3": ".py",
    "pythondata": ".py",
    "pythonml": ".py",
    "c": ".c",
    "cpp": ".cpp",
    "c++": ".cpp",
    "csharp": ".cs",
    "c#": ".cs",
    "java": ".java",
    "kotlin": ".kt",
    "mysql": ".sql",
    "mssql": ".sql",
    "oraclesql": ".sql",
    "sql": ".sql",
    "javascript": ".js",
    "typescript": ".ts",
    "html": ".html",
    "php": ".php",
    "golang": ".go",
    "go": ".go",
    "scala": ".scala",
    "rust": ".rs",
    "ruby": ".rb",
    "bash": ".sh",
    "swift": ".swift",
    "elixir": ".ex",
    "erlang": ".erl",
    "racket": ".rkt",
    "dart": ".dart",
}


@dataclass
class ProblemExport:
    question_id: str
    title: str
    title_slug: str
    difficulty: str
    url: str
    description_html: str
    code: str
    code_filename: str
    language_ext: str
    runtime: str
    memory: str
    submitted_at: str
    topic_tags: List[str] = field(default_factory=list)


def _lang_to_extension(lang: str) -> str:
    """Map a LeetCode language name to a file extension for Pygments highlighting."""
    cleaned = lang.strip().lower()
    if not cleaned:
        return ""
    if cleaned in _LANG_TO_EXT:
        return _LANG_TO_EXT[cleaned]
    if cleaned.startswith("."):
        return cleaned
    return f".{cleaned}"


def _read_submissions_dump(dump_file: Path) -> List[Dict[str, Any]]:
    """Load and validate the local submissions_dump.json array."""
    if not dump_file.exists():
        raise RuntimeError(
            f"Local export file not found: {dump_file}. "
            "Place submissions_dump.json inside ./raw_exports before running."
        )
    try:
        data = json.loads(dump_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"Failed to read {dump_file}: {exc}") from exc

    if not isinstance(data, list):
        raise RuntimeError(
            f"Invalid format in {dump_file}: expected a JSON array of submissions."
        )
    return [item for item in data if isinstance(item, dict)]


def fetch_submissions(
    raw_exports_dir: Path = RAW_EXPORTS_DIR,
    env_path: Path = Path(".env"),  # kept for signature compatibility
) -> None:
    """Validate that the local submissions_dump.json file is present and readable."""
    _ = env_path
    dump_file = raw_exports_dir / "submissions_dump.json"
    _read_submissions_dump(dump_file)


def load_state(state_file: Path = STATE_FILE) -> Dict[str, dict]:
    """Load exported problem state mapping from disk."""
    if not state_file.exists():
        return {}
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}

    if isinstance(data, dict) and isinstance(data.get("exported"), dict):
        return data["exported"]
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {str(item): {"title_slug": str(item)} for item in data}
    return {}


def save_state(exported: Dict[str, dict], state_file: Path = STATE_FILE) -> None:
    """Persist exported problem state mapping atomically."""
    payload = {"exported": exported}
    tmp_path = state_file.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(state_file)


def _is_already_exported(
    exported_state: Dict[str, dict], question_id: str, title_slug: str
) -> bool:
    """Check whether a problem slug or ID is already tracked in exported_state.json."""
    candidate_keys = {title_slug}
    if question_id:
        candidate_keys.add(question_id)
        candidate_keys.add(f"{question_id}-{title_slug}")

    for key in candidate_keys:
        if key in exported_state:
            return True

    for entry in exported_state.values():
        if isinstance(entry, dict):
            if entry.get("title_slug") == title_slug:
                return True
            if question_id and str(entry.get("question_id", "")) == question_id:
                return True
    return False


def _parse_topic_tags(entry: Dict[str, Any]) -> List[str]:
    """Extract normalized topic tag names from topicTags / topic_tags if present."""
    raw_tags = entry.get("topicTags")
    if raw_tags is None:
        raw_tags = entry.get("topic_tags")
    if not isinstance(raw_tags, list):
        return []
    tags: List[str] = []
    for item in raw_tags:
        if isinstance(item, str) and item.strip():
            tags.append(item.strip())
        elif isinstance(item, dict):
            name = str(item.get("name") or "").strip()
            if name:
                tags.append(name)
    return tags


def load_new_problems(
    raw_exports_dir: Path = RAW_EXPORTS_DIR,
    state_file: Path = STATE_FILE,
    difficulty: str = "all",
) -> List[ProblemExport]:
    """Read ./raw_exports/submissions_dump.json and return new filtered problems."""
    dump_file = raw_exports_dir / "submissions_dump.json"
    if not dump_file.exists():
        return []

    entries = _read_submissions_dump(dump_file)
    exported_state = load_state(state_file)
    target_diff = difficulty.lower().strip()

    # Deduplicate by titleSlug, keeping the latest accepted entry.
    latest_by_slug: Dict[str, Dict[str, Any]] = {}
    for entry in entries:
        status = str(entry.get("statusDisplay", "Accepted")).strip().lower()
        if status and status != "accepted":
            continue

        title_slug = str(entry.get("titleSlug") or entry.get("title_slug") or "").strip()
        if not title_slug:
            continue

        prev = latest_by_slug.get(title_slug)
        if prev is None:
            latest_by_slug[title_slug] = entry
        else:
            prev_ts = prev.get("timestamp")
            curr_ts = entry.get("timestamp")
            if curr_ts is not None and prev_ts is not None:
                if curr_ts >= prev_ts:
                    latest_by_slug[title_slug] = entry
            else:
                latest_by_slug[title_slug] = entry

    problems: List[ProblemExport] = []
    for title_slug, entry in latest_by_slug.items():
        question_id = str(entry.get("id") or entry.get("questionFrontendId") or "").strip()
        if _is_already_exported(exported_state, question_id, title_slug):
            continue

        prob_diff = str(entry.get("difficulty") or "Unknown").strip().capitalize()
        if target_diff != "all" and prob_diff.lower() != target_diff:
            continue

        title = str(entry.get("title") or title_slug.replace("-", " ").title()).strip()
        content_html = str(entry.get("content") or "")
        code = str(entry.get("code") or "")
        lang = str(entry.get("lang") or "")
        lang_ext = _lang_to_extension(lang)
        code_filename = f"{title_slug}{lang_ext}" if lang_ext else title_slug
        url = str(entry.get("url") or f"https://leetcode.com/problems/{title_slug}/")

        problems.append(
            ProblemExport(
                question_id=question_id,
                title=title,
                title_slug=title_slug,
                difficulty=prob_diff,
                url=url,
                description_html=content_html,
                code=code,
                code_filename=code_filename,
                language_ext=lang_ext,
                runtime=str(entry.get("runtime") or "").strip(),
                memory=str(entry.get("memory") or "").strip(),
                submitted_at=str(entry.get("submitted_at") or entry.get("timestamp") or "").strip(),
                topic_tags=_parse_topic_tags(entry),
            )
        )

    def _id_sort_key(prob: ProblemExport) -> tuple[int, str]:
        return (int(prob.question_id) if prob.question_id.isdigit() else 999999, prob.title_slug)

    problems.sort(key=_id_sort_key)
    return problems


def mark_problems_exported(
    problems: List[ProblemExport], state_file: Path = STATE_FILE
) -> None:
    """Record newly compiled problems in exported_state.json."""
    exported = load_state(state_file)
    timestamp = datetime.now().isoformat(timespec="seconds")
    for prob in problems:
        exported[prob.title_slug] = {
            "question_id": prob.question_id,
            "title": prob.title,
            "title_slug": prob.title_slug,
            "difficulty": prob.difficulty.lower(),
            "submission_file": prob.code_filename,
            "exported_at": timestamp,
        }
    save_state(exported, state_file=state_file)


def reset_state(difficulty: str = "all", state_file: Path = STATE_FILE) -> None:
    """Remove exported state entries for the given difficulty (or all entries)."""
    target_diff = difficulty.lower().strip()
    if target_diff == "all":
        if state_file.exists():
            save_state({}, state_file=state_file)
        return

    exported = load_state(state_file)
    if not exported:
        return
    remaining = {
        key: entry
        for key, entry in exported.items()
        if isinstance(entry, dict)
        and str(entry.get("difficulty") or "").lower().strip() not in {"", target_diff}
    }
    save_state(remaining, state_file=state_file)
