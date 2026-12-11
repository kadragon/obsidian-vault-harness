#!/usr/bin/env python3
"""Vault note catalog — one line per note, for cheap candidate lookup.

An agent greps this catalog first (path, type, status, #업무 tags, one-line summary)
and opens only the notes it picks, instead of reading index pages or grepping bodies.
The cache refreshes itself on every call: only files whose mtime/size changed are
re-read, so Claude Code and Codex share it without any hook.

Usage:
  python3 .claude/lib/catalog.py search 수강신청 CSP            # AND of terms, case-insensitive
  python3 .claude/lib/catalog.py search 졸업 --status open --type work
  python3 .claude/lib/catalog.py search 오류 --path 14_Changes/incident --archive
  python3 .claude/lib/catalog.py build                          # refresh only, print counts

Output: TSV rows `path  type  status  tags  summary`. 90_Archive/ is left out of
search results unless --archive is given. Exit 0 with rows, 1 with no match.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
ROOTS = ("10_Areas", "11_Routines", "12_Projects", "14_Changes", "20_Training",
         "90_Archive", "_Sources", "_Wiki")
ARCHIVE = "90_Archive/"
CACHE_DIR = VAULT / ".claude" / ".cache"
CACHE_VERSION = 1
HEAD_BYTES = 8192
SUMMARY_MAX = 160
BOM = "\N{ZERO WIDTH NO-BREAK SPACE}"
FENCE = "```"
SKIP_PREFIXES = ("#", ">", "-", "*", "|", "!", "[", "<", FENCE, "---")

FM_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.S)
SUMMARY_HEAD_RE = re.compile(
    r"^>\s*\[!(?:abstract|summary|tldr)\]|^>\s*\[!\w+\][+-]?\s+(?:한 줄 요약|개선 요약|인시던트 요약)\s*$")
TAG_RE = re.compile(r"#업무/[^\s#,;)\]]+")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _fm_value(fm: str, key: str) -> str:
    m = re.search(rf"^{key}:[ \t]*(.*?)[ \t]*$", fm, re.M)
    return m.group(1).strip("\"'") if m else ""


def parse(text: str) -> tuple[str, str, str, str]:
    """Return (type, status, tags, summary) from the head of a note."""
    text = text.lstrip(BOM)
    fm_m = FM_RE.match(text)
    fm = fm_m.group(1) if fm_m else ""
    body = text[fm_m.end():] if fm_m else text
    lines = body.splitlines()
    summary = ""
    for i, line in enumerate(lines):
        if SUMMARY_HEAD_RE.match(line):
            parts = []
            for nxt in lines[i + 1:]:
                if not nxt.startswith(">"):
                    break
                parts.append(nxt.lstrip("> ").strip())
            summary = " ".join(p for p in parts if p)
            break
    if not summary:
        summary = _fm_value(fm, "description") or _fm_value(fm, "summary")
    if not summary:
        for line in lines:
            s = line.strip()
            if s and not s.startswith(SKIP_PREFIXES) and len(s) > 15:
                summary = s
                break
    summary = re.sub(r"\s+", " ", summary)[:SUMMARY_MAX]
    tags = ",".join(sorted(set(TAG_RE.findall(text)))[:3])
    return _fm_value(fm, "type"), _fm_value(fm, "status"), tags, summary


def _read_head(path: Path) -> str:
    with open(path, "rb") as f:
        raw = f.read(HEAD_BYTES)
    return raw.decode("utf-8", errors="ignore")


def refresh(vault: Path = VAULT, cache_dir: Path = CACHE_DIR) -> dict[str, list]:
    """Return {relpath: [mtime_ns, size, type, status, tags, summary]}, refreshing the cache."""
    cache_file = cache_dir / "catalog.json"
    old: dict[str, list] = {}
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        if data.get("version") == CACHE_VERSION:
            old = data["rows"]
    except (OSError, ValueError, KeyError):
        pass
    rows: dict[str, list] = {}
    changed = False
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
                try:
                    st = p.stat()
                except OSError:
                    continue
                rel = nfc(p.relative_to(vault).as_posix())
                prev = old.get(rel)
                if prev and prev[0] == st.st_mtime_ns and prev[1] == st.st_size:
                    rows[rel] = prev
                    continue
                rows[rel] = [st.st_mtime_ns, st.st_size, *parse(_read_head(p))]
                changed = True
    if changed or rows.keys() != old.keys():
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": CACHE_VERSION, "rows": rows}, ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, cache_file)
    return rows


def search(rows: dict[str, list], terms: list[str], *, note_type=None, status=None,
           path=None, archive=False) -> list[str]:
    needles = [nfc(t).casefold() for t in terms]
    prefix = nfc(path).replace("\\", "/") if path else None
    out = []
    for rel in sorted(rows):
        _, _, t, s, tags, summ = rows[rel]
        if not archive and rel.startswith(ARCHIVE) and not (prefix and prefix.startswith(ARCHIVE)):
            continue
        if prefix and not rel.startswith(prefix):
            continue
        if note_type and t != note_type:
            continue
        if status and s != status:
            continue
        line = "\t".join((rel, t, s, tags, summ))
        if all(n in line.casefold() for n in needles):
            out.append(line)
    return out


def main(argv=None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("terms", nargs="*")
    s.add_argument("--type")
    s.add_argument("--status")
    s.add_argument("--path", help="vault-relative path prefix, e.g. 10_Areas/졸업")
    s.add_argument("--archive", action="store_true", help="include 90_Archive/")
    s.add_argument("--limit", type=int, default=40)
    sub.add_parser("build")
    args = ap.parse_args(argv)
    rows = refresh()
    if args.cmd == "build":
        print(f"{len(rows)} notes cataloged -> {CACHE_DIR / 'catalog.json'}")
        return 0
    if not (args.terms or args.type or args.status or args.path):
        ap.error("give at least one term or filter")
    hits = search(rows, args.terms, note_type=args.type, status=args.status,
                  path=args.path, archive=args.archive)
    for line in hits[:args.limit]:
        print(line)
    if len(hits) > args.limit:
        print(f"... {len(hits) - args.limit} more (narrow the terms or raise --limit)")
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
