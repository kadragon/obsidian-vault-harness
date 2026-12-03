#!/usr/bin/env python3
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
from hook_io import run_standalone
from vault_path import HOOK_SKIP, VaultPath, filesystem_path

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
DUE_DATE_SKIP = (*HOOK_SKIP, "/20_Training/")
LEGACY_QUEUE_PATH_MARKERS = ("backlog.md", "tasks.md")


def _date_token(line, marker):
    """Return marker presence and the token following it, if any."""
    m = re.search(re.escape(marker) + r"(?:[ \t]+(\S+))?", line)
    return (m is not None, None if not m else m.group(1))


def _date_issue(line, marker, required):
    """Return a warning fragment for a missing or invalid required date."""
    present, token = _date_token(line, marker)
    label = DATE_MARKERS[marker]
    if not present:
        if required:
            return f"{marker} YYYY-MM-DD ({label}) 누락"
        return None
    if token is None:
        return f"{marker} 값 누락 ({label})"
    if not DATE_RE.fullmatch(token):
        return f"{marker} 값 {token!r}은 YYYY-MM-DD 형식이 아님"
    try:
        datetime.date.fromisoformat(token)
    except ValueError:
        return f"{marker} 날짜 {token}은 유효하지 않음"
    return None


def check(fp, tool_name=None):
    if not fp:
        return None

    path = VaultPath(fp)
    if (not path.is_markdown or path.matches_hook_exclusions(DUE_DATE_SKIP)
            or path.matches(LEGACY_QUEUE_PATH_MARKERS)):
        return None

    p = filesystem_path(fp)
    if not p.exists():
        return None

    try:
        text = p.read_text(encoding="utf-8-sig")
    except Exception:
        return None

    warnings = []
    fence = ""
    for line in text.splitlines():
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
            warnings.append(f"  {line.strip()}\n    → 점검: {'; '.join(issues)}")

    if warnings:
        return "[WARNING] 할일 날짜 점검:\n" + "\n".join(warnings)
    return None


if __name__ == "__main__":
    sys.exit(run_standalone(check))
