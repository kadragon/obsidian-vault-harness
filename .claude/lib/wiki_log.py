#!/usr/bin/env python3
"""_Wiki/log.md rotation — keep the live log to the current month.

Writers keep appending to `_Wiki/log.md` exactly as before. Rotation moves every
`## ...` section whose heading date falls in an earlier month to
`_Wiki/log/log-YYYY-MM.md` (original order kept), so reading or grepping the live log
stays cheap. Readers that need full history (close-date lookups, dedupe) use
`log_files()`, which returns the archives plus the live log.

Usage:
  python3 .claude/lib/wiki_log.py rotate            # move past months out of log.md
  python3 .claude/lib/wiki_log.py rotate --dry-run  # report only
  python3 .claude/lib/wiki_log.py rotate --quiet    # SessionStart: print only when it moved something

Sections with no parseable heading date stay in log.md. Skips while the status-sync
log lock (`_Wiki/.status-sync-log.lock`) exists. Exit 0 always.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
HEADING_DATE_RE = re.compile(r"^## \[?(\d{4})-(\d{2})-\d{2}")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
LOCK_NAME = ".status-sync-log.lock"


def live_log(vault: Path) -> Path:
    return vault / "_Wiki" / "log.md"


def archive_dir(vault: Path) -> Path:
    return vault / "_Wiki" / "log"


def log_files(vault: Path) -> list[Path]:
    """Archives (oldest first) then the live log — every file that holds log entries."""
    files = sorted(archive_dir(vault).glob("log-????-??.md"))
    live = live_log(vault)
    return files + ([live] if live.exists() else [])


def split_sections(text: str) -> tuple[str, list[str]]:
    """Split into (preamble, [section, ...]); a section starts at a '## ' line outside fences."""
    lines = text.splitlines(keepends=True)
    preamble: list[str] = []
    sections: list[list[str]] = []
    fence = None
    for line in lines:
        m = FENCE_RE.match(line)
        if m:
            fence = None if fence and m.group(1)[0] == fence else (fence or m.group(1)[0])
        if fence is None and line.startswith("## "):
            sections.append([line])
        elif sections:
            sections[-1].append(line)
        else:
            preamble.append(line)
    return "".join(preamble), ["".join(s) for s in sections]


def section_month(section: str) -> str | None:
    m = HEADING_DATE_RE.match(section)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def _archive_header(month: str) -> str:
    return (f"---\ntype: wiki\nstatus: active\n---\n\n# LLM Wiki Log — {month}\n\n"
            f"> [!info] {month} 항목 보관본. 현재 달 항목은 [[_Wiki/log]]에 있다.\n\n")


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    os.replace(tmp, path)


def rotate(vault: Path = VAULT, today: date | None = None, dry_run: bool = False) -> dict:
    today = today or date.today()
    current = f"{today.year:04d}-{today.month:02d}"
    live = live_log(vault)
    if not live.exists():
        return {"moved": {}, "skipped": "no log"}
    if (live.parent / LOCK_NAME).exists():
        return {"moved": {}, "skipped": "status-sync lock present"}
    text = live.read_text(encoding="utf-8")
    preamble, sections = split_sections(text)
    keep: list[str] = []
    moved: dict[str, list[str]] = {}
    for sec in sections:
        month = section_month(sec)
        if month and month < current:
            moved.setdefault(month, []).append(sec)
        else:
            keep.append(sec)
    counts = {m: len(v) for m, v in sorted(moved.items())}
    if dry_run or not moved:
        return {"moved": counts, "skipped": None}
    adir = archive_dir(vault)
    adir.mkdir(exist_ok=True)
    for month, secs in sorted(moved.items()):
        target = adir / f"log-{month}.md"
        existing = target.read_text(encoding="utf-8") if target.exists() else _archive_header(month)
        if not existing.endswith("\n"):
            existing += "\n"
        body = "".join(s if s.endswith("\n") else s + "\n" for s in secs)
        _atomic_write(target, existing + body)
    _atomic_write(live, preamble + "".join(keep))
    return {"moved": counts, "skipped": None}


def main(argv=None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rotate")
    r.add_argument("--vault", type=Path, default=VAULT)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    try:
        res = rotate(args.vault.resolve(), dry_run=args.dry_run)
    except OSError as exc:
        print(f"wiki_log rotate failed: {exc}", file=sys.stderr)
        return 0
    if res["skipped"] and not args.quiet:
        print(f"skipped: {res['skipped']}")
    if res["moved"] or not args.quiet:
        verb = "would move" if args.dry_run else "moved"
        detail = ", ".join(f"{m}: {n}" for m, n in res["moved"].items()) or "nothing"
        print(f"_Wiki/log.md rotation {verb} sections -> {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
