#!/usr/bin/env python3
"""Open-task lookup across the vault — the agent-side twin of _Wiki/대시보드.md.

The dashboard is dataviewjs and only renders inside Obsidian; this script reads the
same Tasks-plugin markers (📅 due · ⏳ scheduled · 🛫 start) straight from the notes.

Usage:
  python3 .claude/lib/todo.py                     # active + deadlines within 7 weekdays
  python3 .claude/lib/todo.py --days 14           # explicit calendar-day window (0 = active only)
  python3 .claude/lib/todo.py --path 10_Areas/졸업 # one area or folder
  python3 .claude/lib/todo.py --undated           # open tasks with no 📅/⏳/🛫 date
  python3 .claude/lib/todo.py --all               # every open task, dated first

Output: `DATE KIND STATUS  path:line  task text`, sorted by urgency and date. A summary line ends the
output. Exit 0 always (an empty list is a valid answer).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_markdown import tasks  # noqa: E402
from due_date_rules import task_date  # noqa: E402

VAULT = Path(__file__).resolve().parents[2]
ROOTS = ("10_Areas", "11_Routines", "12_Projects", "14_Changes", "20_Training", "_Wiki")
MARKER_RE = re.compile(r"[➕📅⏳🛫✅🔁⏫🔼🔽🔺⏬]\s*(?:\d{4}-\d{2}-\d{2})?")
TEXT_MAX = 120


def weekdays_before(due: date, count: int) -> date:
    while count:
        due -= timedelta(days=1)
        if due.weekday() < 5:
            count -= 1
    return due


def status(row, today: date) -> str:
    due = row["date"] if row["kind"] == "due" else None
    if due and due <= today:
        return "late" if due < today else "today"
    if row["start"]:
        return "active" if row["start"] <= today else "future"
    if row["scheduled"] and row["scheduled"] <= today:
        return "active"
    if due and weekdays_before(due, 3) <= today:
        return "active"
    if due and weekdays_before(due, 7) <= today:
        return "next"
    return "future" if row["date"] else "undated"


def collect(vault: Path = VAULT, path: str | None = None) -> list[dict]:
    prefix = unicodedata.normalize("NFC", path).replace("\\", "/") if path else None
    rows = []
    for root in ROOTS:
        base = vault / root
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for name in filenames:
                if not name.endswith(".md") or ".sync-conflict-" in name:
                    continue
                p = Path(dirpath) / name
                rel = unicodedata.normalize("NFC", p.relative_to(vault).as_posix())
                if prefix and not rel.startswith(prefix):
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
                if "[ ]" not in text:
                    continue
                for task in tasks(text):
                    if task.checked or "❌" in task.body:
                        continue
                    due = task_date(task.line, "📅")[1]
                    sched = task_date(task.line, "⏳")[1]
                    start = task_date(task.line, "🛫")[1]
                    when = due or start or sched
                    kind = "due" if due else "start" if start else "sched" if sched else ""
                    body = MARKER_RE.sub("", task.body)
                    body = re.sub(r"\s+", " ", body).strip()[:TEXT_MAX]
                    rows.append({"date": when, "kind": kind, "start": start, "scheduled": sched,
                                 "path": rel, "line": task.number, "text": body})
    return rows


def select(rows, *, today: date, days: int | None, undated: bool, everything: bool):
    if undated:
        return [r for r in rows if r["date"] is None]
    if everything:
        return rows
    horizon = today + timedelta(days=7 if days is None else days)
    picked = []
    for row in rows:
        state = status(row, today)
        planned = row["start"] or row["scheduled"]
        if state in ("late", "today", "active"):
            picked.append(row)
        elif planned and planned <= horizon:
            picked.append(row)
        elif days is None and state == "next":
            picked.append(row)
        elif days and row["kind"] == "due" and row["date"] <= horizon:
            picked.append(row)
    return picked


def main(argv=None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--days", type=int, help="Calendar days to preview, 0 for active tasks only")
    ap.add_argument("--path", help="vault-relative path prefix")
    ap.add_argument("--undated", action="store_true")
    ap.add_argument("--all", action="store_true", dest="everything")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today)")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else date.today()
    rows = collect(path=args.path)
    picked = select(rows, today=today, days=args.days, undated=args.undated,
                    everything=args.everything)
    order = ("late", "today", "active", "next", "future", "undated")
    picked.sort(key=lambda r: (order.index(status(r, today)), r["date"] or date.max, r["path"], r["line"]))
    for r in picked:
        d = r["date"].isoformat() if r["date"] else "----------"
        flag = "!" if status(r, today) == "late" else " "
        print(f"{d}{flag}{r['kind']:<5} {status(r, today):<7}  {r['path']}:{r['line']}  {r['text']}")
    overdue = sum(1 for r in rows if status(r, today) == "late")
    undated_n = sum(1 for r in rows if r["date"] is None)
    print(f"-- {len(picked)} shown · open {len(rows)} · overdue {overdue} · undated {undated_n}"
          " ('!' = overdue)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
