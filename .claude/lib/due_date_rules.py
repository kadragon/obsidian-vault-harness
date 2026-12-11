"""Task date-marker parsing and validation for Obsidian notes."""
from __future__ import annotations

from datetime import date
import re

from vault_path import HOOK_SKIP, VaultPath

DATE_MARKERS = {
    "➕": "추가일",
    "📅": "마감일",
    "⏳": "예정일",
    "🛫": "시작일",
    "✅": "완료일",
}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TASK_RE = re.compile(r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)])\s+\[([ xX])\](?=\s|$)")
FENCE_RE = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})(.*)$")
LEGACY_QUEUE_PATH_MARKERS = ("backlog.md", "tasks.md")


def task_date(line: str, marker: str) -> tuple[str | None, date | None]:
    """Return the raw token and calendar date. An empty token marks a missing value."""
    match = re.search(re.escape(marker) + r"(?:[ \t]+(\S+))?", line)
    if match is None:
        return None, None
    token = match.group(1) or ""
    if DATE_RE.fullmatch(token):
        try:
            return token, date.fromisoformat(token)
        except ValueError:
            pass
    return token, None


def _date_issue(line, marker, required):
    token, value = task_date(line, marker)
    label = DATE_MARKERS[marker]
    if token is None:
        if required:
            return f"{marker} YYYY-MM-DD ({label}) 누락"
        return None
    if not token:
        return f"{marker} 값 누락 ({label})"
    if value is None:
        if not DATE_RE.fullmatch(token):
            return f"{marker} 값 {token!r}은 YYYY-MM-DD 형식이 아님"
        return f"{marker} 날짜 {token}은 유효하지 않음"
    return None


def in_scope(path: VaultPath, *, skip=HOOK_SKIP) -> bool:
    return (path.is_markdown and not path.matches_hook_exclusions((*skip, "/20_Training/"))
            and not path.matches(LEGACY_QUEUE_PATH_MARKERS))


def check(path: VaultPath, text: str, *, skip=HOOK_SKIP) -> list[tuple[int, str]]:
    if not in_scope(path, skip=skip):
        return []

    warnings = []
    fence = ""
    for line_no, line in enumerate(text.removeprefix("\ufeff").splitlines(), 1):
        marker = FENCE_RE.match(line)
        if marker:
            run, tail = marker.groups()
            if not fence:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not tail.strip():
                fence = ""
            continue
        if fence:
            continue
        task = TASK_RE.match(line)
        if not task:
            continue

        issues = []
        created_issue = _date_issue(line, "➕", required=True)
        if created_issue:
            issues.append(created_issue)
        for marker in ("📅", "⏳", "🛫"):
            issue = _date_issue(line, marker, required=False)
            if issue:
                issues.append(issue)
        if task[1].lower() == "x":
            completed_issue = _date_issue(line, "✅", required=True)
            if completed_issue:
                issues.append(completed_issue)

        if issues:
            warnings.append((line_no, f"  {line.strip()}\n    → 점검: {'; '.join(issues)}"))

    return warnings
