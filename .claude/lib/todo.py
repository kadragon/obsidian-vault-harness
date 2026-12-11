#!/usr/bin/env python3
"""Open-task lookup across the vault — the agent-side twin of _Wiki/대시보드.md.

The dashboard is dataviewjs and only renders inside Obsidian; this script reads the
same Tasks-plugin markers (📅 due · ⏳ scheduled · 🛫 start) straight from the notes.

Usage:
  python3 .claude/lib/todo.py                     # overdue + due/scheduled within 7 days
  python3 .claude/lib/todo.py --days 14           # widen the window
  python3 .claude/lib/todo.py --path 10_Areas/졸업 # one area or folder
  python3 .claude/lib/todo.py --undated           # open tasks with no 📅/⏳ date
  python3 .claude/lib/todo.py --all               # every open task, dated first

Output: `DATE KIND  path:line  task text`, sorted by date. A summary line ends the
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
from due_date_rules import FENCE_RE, TASK_RE, task_date  # noqa: E402

VAULT = Path(__file__).resolve().parents[2]
ROOTS = ("10_Areas", "11_Routines", "12_Projects", "14_Changes", "20_Training", "_Wiki")
MARKER_RE = re.compile(r"[➕📅⏳🛫✅🔁⏫🔼🔽🔺⏬]\s*(?:\d{4}-\d{2}-\d{2})?")
TEXT_MAX = 120


def open_tasks(text: str):
    """Yield (line_no, line) for unchecked tasks outside code fences."""
    fence = ""
    for no, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if m:
            run, tail = m.groups()
            if not fence:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not tail.strip():
                fence = ""
            continue
        if fence:
            continue
        t = TASK_RE.match(line)
        if t and t.group(1) == " ":
            yield no, line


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
                for no, line in open_tasks(text):
                    due = task_date(line, "📅")[1]
                    sched = task_date(line, "⏳")[1]
                    when, kind = (due, "due") if due else ((sched, "sched") if sched else (None, ""))
                    body = MARKER_RE.sub("", TASK_RE.sub("", line, count=1))
                    body = re.sub(r"\s+", " ", body).strip()[:TEXT_MAX]
                    rows.append({"date": when, "kind": kind, "path": rel, "line": no, "text": body})
    return rows


def select(rows, *, today: date, days: int, undated: bool, everything: bool):
    if undated:
        return [r for r in rows if r["date"] is None]
    if everything:
        return rows
    horizon = today + timedelta(days=days)
    return [r for r in rows if r["date"] is not None and r["date"] <= horizon]


def main(argv=None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--path", help="vault-relative path prefix")
    ap.add_argument("--undated", action="store_true")
    ap.add_argument("--all", action="store_true", dest="everything")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today)")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else date.today()
    rows = collect(path=args.path)
    picked = select(rows, today=today, days=args.days, undated=args.undated,
                    everything=args.everything)
    picked.sort(key=lambda r: (r["date"] or date.max, r["path"], r["line"]))
    for r in picked:
        d = r["date"].isoformat() if r["date"] else "----------"
        flag = "!" if r["date"] and r["date"] < today else " "
        print(f"{d}{flag}{r['kind']:<5}  {r['path']}:{r['line']}  {r['text']}")
    overdue = sum(1 for r in rows if r["date"] and r["date"] < today)
    undated_n = sum(1 for r in rows if r["date"] is None)
    print(f"-- {len(picked)} shown · open {len(rows)} · overdue {overdue} · undated {undated_n}"
          " ('!' = overdue)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
