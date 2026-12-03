#!/usr/bin/env python3
"""Collect notes from a target week for the weekly change-log-compile report.

Scans:
  - 10_Areas/{INCLUDED_AREAS}/   — work notes (area notes)
  - 14_Changes/improvement/       — technical improvements
  - 14_Changes/incident/          — incidents
  - 12_Projects/*/{PROJECT_CHANGE_DIRS}/ — `type: change` notes kept with their project
                                    (e.g. 보안감사후속 theme folders)

Criteria: notes whose `✅ YYYY-MM-DD` completion dates or `date created` frontmatter falls in the target week.
Excluded: in-week notes with frontmatter `weekly_exclude: true` (`excluded` count + `excluded_paths`).

Output (stdout): JSON with week range and list of note metadata.

Usage:
    python3 collect_weekly_notes.py [--week YYYY-MM-DD] [--vault PATH]

    --week   Any date inside the desired week (Mon-Sun).
             Defaults to the previous full week relative to today.
    --vault  Vault root path. Defaults to cwd.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import change_naming  # noqa: E402

# Windows Bash shells default to cp949; force UTF-8 for JSON output.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
elif hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# Folders inside 10_Areas/ to include (all others are excluded)
INCLUDED_AREAS = [
    "AI플랫폼",
    "강사료퇴직금",
    "개발공통",
    "교수업적",
    "교직",
    "등록",
    "수강신청",
    "수업성적",
    "시설물이용",
    "전임교원공채",
    "졸업",
]

# Project folders (under 12_Projects/{year}/) whose `type: change` notes are also collected
PROJECT_CHANGE_DIRS = ["보안감사후속"]

# How area names map to the top-level output category
CATEGORY_MAP: dict[str, str] = {
    "수업성적": "학사",
    "수강신청": "학사",
    "졸업": "학사",
    "교직": "학사",
    "등록": "학사",
    "학적": "학사",
    "교수업적": "행정",
    "시설물이용": "행정",
    "전임교원공채": "부속",
    "부속공통": "부속",
    "사도교육원": "부속",
    "종합교육연수원": "부속",
    "인권센터": "부속",
    "장애학생지원센터": "부속",
    "정보전산원": "부속",
    "교수지원과": "부속",
    "대학본부": "부속",
    "강사료퇴직금": "행정",
    "교육연구학생지도": "행정",
    "AI플랫폼": "공통",
    "개발공통": "공통",
    "시스템": "공통",
}

# Non-standard tag prefixes found in some 14_Changes notes → canonical area
TAG_ALIAS: dict[str, str | None] = {
    "교무": "수업성적",
    "수업": "수업성적",
    "성적": "수업성적",
    "시간표": "수업성적",
    "수강": "수강신청",
    "교직이수": "교직",
    "시설": "시설물이용",
    "교원임용": "전임교원공채",
    "통합학사": "시스템",
    "행정": None,  # Need second level — handled separately
}


def prev_week_range(ref: date | None = None) -> tuple[date, date]:
    """Return (monday, sunday) of the full week before the reference date's week."""
    if ref is None:
        ref = date.today()
    days_back = ref.weekday() + 7
    mon = ref - timedelta(days=days_back)
    return mon, mon + timedelta(days=6)


def parse_date_value(val: str) -> date | None:
    try:
        return date.fromisoformat(val.strip()[:10])
    except ValueError:
        return None


def read_frontmatter_date(text: str, key: str) -> date | None:
    m = re.search(rf"^{re.escape(key)}:\s*(.+)$", text, re.MULTILINE)
    return parse_date_value(m.group(1)) if m else None


def extract_title(text: str, fallback: Path) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    title = m.group(1).strip() if m else fallback.stem.lstrip("_")
    parsed = change_naming.parse_name(title)
    if parsed:
        return " ".join(p for p in (parsed["screen_id"], parsed["summary"]) if p)
    return title


def first_tag(text: str) -> str | None:
    m = re.search(r"#업무/[^\s#]+", text, re.MULTILINE)
    return m.group(0) if m else None


def is_excluded(text: str) -> bool:
    """True when the note opts out of the change-log-compile via frontmatter flag.

    Flag: `weekly_exclude: true` (or `yes`, case-insensitive).
    Intended for 단순 1회성 처리 only (SKILL.md Step 2) — 미완료 개발 must not be flagged,
    so the orchestrator reviews `excluded_paths` and proposes unflagging such notes.
    """
    frontmatter = re.match(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", text, re.MULTILINE | re.DOTALL)
    if frontmatter is None:
        return False
    m = re.search(
        r"^weekly_exclude:[ \t]*(true|yes)[ \t]*(?:#.*)?$",
        frontmatter.group(1),
        re.MULTILINE | re.IGNORECASE,
    )
    return m is not None


def find_completed_todo_dates(text: str) -> list[date]:
    """Return dates from completed todos — ✅ YYYY-MM-DD (explicit done) or
    📅 YYYY-MM-DD on a checked - [x] line (due date as proxy when no ✅)."""
    results = []
    for m in re.finditer(r"✅\s*(\d{4}-\d{2}-\d{2})", text):
        d = parse_date_value(m.group(1))
        if d is not None:
            results.append(d)
    # Fallback: checked todo with 📅 but no ✅ anywhere on the line
    for m in re.finditer(r"^- \[x\](?![^\n]*✅)[^\n]*📅\s*(\d{4}-\d{2}-\d{2})", text, re.MULTILINE):
        d = parse_date_value(m.group(1))
        if d is not None:
            results.append(d)
    return results


def matched_date_in_range(text: str, start: date, end: date) -> str | None:
    todo_dates = [d for d in find_completed_todo_dates(text) if start <= d <= end]
    if todo_dates:
        return min(todo_dates).isoformat()  # earliest done date → note enters the week it first completed
    dc = read_frontmatter_date(text, "date created")
    if dc and start <= dc <= end:
        return dc.isoformat()
    return None


def infer_area_from_tag(text: str) -> str | None:
    """Extract the canonical area from the first #업무/ tag found in the note."""
    m = re.search(r"#업무/([^\s#/]+)(?:/([^\s#/]+))?", text)
    if not m:
        return None
    first = m.group(1)
    second = m.group(2)

    # Direct match to known areas
    if first in CATEGORY_MAP:
        return first

    # Alias map
    alias = TAG_ALIAS.get(first)
    if alias is not None:
        return alias

    # Older change notes put known attached domains under 기타.
    if first == "기타" and second and CATEGORY_MAP.get(second) == "부속":
        return second

    # Special case: #업무/{학사|행정|부속}/{area}/... — use second segment
    if first in ("학사", "행정", "부속") and second:
        # Direct match
        if second in CATEGORY_MAP:
            return second
        # Alias match
        alias2 = TAG_ALIAS.get(second)
        if alias2 is not None:
            return alias2
        # Prefix match (e.g., 교수업적평가 → 교수업적)
        for area in CATEGORY_MAP:
            if second.startswith(area):
                return area
        return second  # Return as-is even if not in map

    return first  # Fall through with raw value


def collect_10areas(vault: Path, start: date, end: date) -> tuple[list[dict], list[str]]:
    results = []
    excluded = []
    areas_root = vault / "10_Areas"
    for area in INCLUDED_AREAS:
        area_path = areas_root / area
        if not area_path.exists():
            continue
        for md in area_path.rglob("*.md"):
            text = md.read_text(encoding="utf-8", errors="ignore")
            if not text.startswith("---"):
                continue  # Skip non-markdown attachment files (no frontmatter)
            matched = matched_date_in_range(text, start, end)
            if matched and is_excluded(text):
                excluded.append(str(md))  # Only exclusions that would have landed in this week.
                continue
            if matched:
                results.append(
                    {
                        "path": str(md),
                        "area": area,
                        "category": CATEGORY_MAP.get(area, "기타"),
                        "source": "10_Areas",
                        "title": extract_title(text, md),
                        "matched_date": matched,
                        "tag": first_tag(text),
                    }
                )
    return results, excluded


def collect_14changes(vault: Path, start: date, end: date) -> tuple[list[dict], list[str]]:
    results = []
    excluded = []
    changes_root = vault / "14_Changes"
    for sub in ("improvement", "incident"):
        sub_path = changes_root / sub
        if not sub_path.exists():
            continue
        for md in sub_path.rglob("*.md"):
            text = md.read_text(encoding="utf-8", errors="ignore")
            if not text.startswith("---"):
                continue
            matched = matched_date_in_range(text, start, end)
            if matched and is_excluded(text):
                excluded.append(str(md))  # Only exclusions that would have landed in this week.
                continue
            if matched:
                area = infer_area_from_tag(text)
                results.append(
                    {
                        "path": str(md),
                        "area": area or sub,
                        "category": CATEGORY_MAP.get(area or "", "기타"),
                        "source": f"14_Changes/{sub}",
                        "title": extract_title(text, md),
                        "matched_date": matched,
                        "tag": first_tag(text),
                    }
                )
    return results, excluded


def is_change_note(text: str) -> bool:
    """True when frontmatter declares `type: change` (project hubs/records are `type: project`)."""
    frontmatter = re.match(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", text, re.MULTILINE | re.DOTALL)
    return bool(frontmatter and re.search(r"^type:\s*change\s*$", frontmatter.group(1), re.MULTILINE))


def collect_project_changes(vault: Path, start: date, end: date) -> tuple[list[dict], list[str]]:
    """Change notes kept inside project folders (PROJECT_CHANGE_DIRS) instead of 14_Changes/.

    Only `type: change` notes count: hubs and `0. 감사·조치 기록/` notes are `type: project`
    and hold moved schedule history whose ✅ dates would otherwise flood the report.
    """
    results = []
    excluded = []
    projects_root = vault / "12_Projects"
    if not projects_root.exists():
        return results, excluded
    for year_dir in sorted(p for p in projects_root.iterdir() if p.is_dir()):
        for name in PROJECT_CHANGE_DIRS:
            base = year_dir / name  # APFS lookup is normalization-insensitive (NFC literal OK)
            if not base.is_dir():
                continue
            for md in base.rglob("*.md"):
                text = md.read_text(encoding="utf-8", errors="ignore")
                if not is_change_note(text):
                    continue
                matched = matched_date_in_range(text, start, end)
                if matched and is_excluded(text):
                    excluded.append(str(md))
                    continue
                if matched:
                    area = infer_area_from_tag(text)
                    results.append(
                        {
                            "path": str(md),
                            "area": area or name,
                            "category": CATEGORY_MAP.get(area or "", "기타"),
                            "source": f"12_Projects/{name}",
                            "title": extract_title(text, md),
                            "matched_date": matched,
                            "tag": first_tag(text),
                        }
                    )
    return results, excluded


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--week",
        default=None,
        help="Any date in the target week (YYYY-MM-DD). Default: previous full week.",
    )
    p.add_argument("--vault", default=".", help="Vault root (default: cwd)")
    args = p.parse_args()

    ref = date.fromisoformat(args.week) if args.week else None
    if ref is None:
        start, end = prev_week_range()
    else:
        start = ref - timedelta(days=ref.weekday())
        end = start + timedelta(days=6)
    vault = Path(args.vault).resolve()

    notes_10, excluded_10 = collect_10areas(vault, start, end)
    notes_14, excluded_14 = collect_14changes(vault, start, end)
    notes_pj, excluded_pj = collect_project_changes(vault, start, end)
    notes = notes_10 + notes_14 + notes_pj
    notes.sort(key=lambda n: (n["category"], n["area"], n["matched_date"]))
    excluded_all = excluded_10 + excluded_14 + excluded_pj

    print(
        json.dumps(
            {
                "week_start": start.isoformat(),
                "week_end": end.isoformat(),
                "count": len(notes),
                "excluded": len(excluded_all),
                "excluded_paths": excluded_all,
                "notes": notes,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
