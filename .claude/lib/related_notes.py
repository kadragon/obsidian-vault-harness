#!/usr/bin/env python3
"""Find exact-match Obsidian note candidates from a Markdown draft or a saved note."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from change_naming import ISO_DATE_RE, SCREEN_ID_RE, SYSTEMS, nfc
from note_rules import FRONTMATTER_RE, _fm_scalar
from vault_markdown import lines_outside_fences
from vault_path import VaultPath

NOTE_ROOTS = ("10_Areas", "12_Projects", "14_Changes", "_Wiki/topics")
MOC_SUFFIX = "-운영-MOC"
MOC_SCORE = 12
TAG_RE = re.compile(r"(?<![\w/#])#(업무|부서)/([\w-]+(?:/[\w-]+)*)(?![\w/{-])")
WIKI_RE = re.compile(r"\[\[([^\]\n#|]+)(?:[#|][^\]\n]*)?\]\]")
SCREEN_RE = re.compile(rf"(?<!\w){SCREEN_ID_RE.pattern}(?!\w)", re.IGNORECASE)
SYSTEM_RE = re.compile(
    r"(?<![\w/.-])(" + "|".join(map(re.escape, SYSTEMS))
    + r")(?:(?:에서|으로|에게|까지|부터|처럼|보다|와|과|로|에)(?:의|는|도|만)?|[은는이가을를도만의])?"
      r"(?![\w/.-])",
    re.IGNORECASE,
)
REF_URL_RE = re.compile(
    r"https?://([\w.:-]+/[\w.-]+(?:/[\w.-]+)+)/(pulls?|issues|-/merge_requests|-/issues)/(\d+)\b",
    re.IGNORECASE,
)
BARE_REF_RE = re.compile(r"(?<![\w/#])(PR|issue|이슈)\s*#?\s*(\d+)\b", re.IGNORECASE)
DOC_RE = re.compile(
    r"(?<![\w/-])([가-힣A-Za-z][가-힣A-Za-z0-9·]*?(?:과|팀|원|실|국|부|단|처|본부|센터|위원회))"
    r"[ \t]*[-–][ \t]*(\d+)(?![A-Za-z0-9_])"
    r"(?:[ \t`]*\([ \t]*(?:시행[ \t]+)?"
    r"([0-9]{4})\.[ \t]*([0-9]{1,2})\.[ \t]*([0-9]{1,2})\.?"
    r"(?=[ \t]*(?:시행[ \t]*)?(?:\)|,[^()\r\n]*\))))?"
)
# A label that opens its line or table cell and names the note's own number. 접수번호 is the
# receiving office's number, and a prefix such as 관련 makes the label a cross-reference.
OWNER_LABEL_RE = re.compile(
    r"[ \t>*+|-]*(?:[0-9]+[.)][ \t]*)?\**(?:문서번호|공문번호|시행번호|발신번호|생산번호)[ \t*|`]*[:：]?[ \t*|`]*"
)
# A parenthetical date the strict form above did not accept (nested, qualified or other forms).
UNPARSED_DATE_RE = re.compile(
    r"[ \t`]*\([^)\n]*?(?<![0-9])(?:19|20)[0-9]{2}[ \t]*[.\-/년][ \t]*[0-9]{1,2}[ \t]*[.\-/월]"
)
SCORE = {
    "screen_id": 64, "issue_pr": 64, "document_number": 64, "person": 16,
    "domain_moc": 8, "department": 4, "system": 1,
}


@dataclass
class Signals:
    fields: dict[str, set[str]]
    document_years: dict[str, set[str]]
    unscoped_refs: set[str]


def extract(text: str, path: Path | None = None, domain: str = "") -> Signals:
    text = nfc(text).replace("\r\n", "\n").lstrip("\ufeff")
    framing = FRONTMATTER_RE.match(text)
    fm, body = (framing[1], text[framing.end():]) if framing else ("", text)
    body = "\n".join(line for _, line in lines_outside_fences(body))
    visible = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    tags = TAG_RE.findall(re.sub(r"`+[^`\n]+`+", "", visible))
    fields = {key: set() for key in SCORE}
    departments = {value for kind, value in tags if kind == "부서"}
    fields["department"] = {value.split("/")[0] for value in departments}
    fields["person"] = {value for value in departments
                        if "/" in value and re.fullmatch(r"[^_].*_[^_]+", value.rsplit("/", 1)[-1])}
    fields["domain_moc"] = {value.split("/")[0] for kind, value in tags if kind == "업무"}
    fields["domain_moc"].update(
        Path(target).stem.removesuffix(MOC_SUFFIX)
        for target in WIKI_RE.findall(visible)
        if Path(target).stem.endswith(MOC_SUFFIX)
    )
    if domain:
        fields["domain_moc"].add(nfc(domain))
    if path and len(path.parts) >= 2 and path.parts[0] == "10_Areas":
        fields["domain_moc"].add(nfc(path.parts[1]))

    system = _fm_scalar(fm, "system")
    legacy_system_source = re.split(r"^##\s", visible, maxsplit=1, flags=re.MULTILINE)[0]
    fields["system"] = {value.casefold() for value in SYSTEM_RE.findall(system or legacy_system_source)
                        if value != "공통" or system}
    screen = _fm_scalar(fm, "screen_id")
    fields["screen_id"] = {value.lower() for value in SCREEN_RE.findall(screen or visible)}
    for repo, kind, number in REF_URL_RE.findall(visible):
        label = "issue" if kind.lower().endswith("issues") else "pr"
        fields["issue_pr"].add(f"{repo.lower()}/{label}#{number}")
    qualified = {ref.rsplit("/", 1)[-1] for ref in fields["issue_pr"]}
    unscoped = {
        f"{'pr' if kind.lower() == 'pr' else 'issue'}#{number}"
        for kind, number in BARE_REF_RE.findall(visible)
    } - qualified

    doc_years: dict[str, set[str]] = {}
    bare, unparsed, owned = set(), set(), set()
    own_dated = False
    for match in DOC_RE.finditer(visible):
        office, number, year, month, day = match.groups()
        key = f"{office}-{number}"
        labeled = OWNER_LABEL_RE.fullmatch(visible, visible.rfind("\n", 0, match.start()) + 1, match.start())
        if year:
            try:
                date(int(year), int(month), int(day))
            except ValueError:
                unparsed.add(key)
            else:
                doc_years.setdefault(key, set()).add(year)
                own_dated |= bool(labeled)
                continue
        elif UNPARSED_DATE_RE.match(visible, match.end()):
            unparsed.add(key)
        else:
            bare.add(key)
        if labeled:
            owned.add(key)

    # doc_date dates the note's own number. An already dated number needs an ownership label
    # to receive an additional year.
    doc_date = _fm_scalar(fm, "doc_date") or ""
    contested = doc_years.keys() | unparsed
    primary = (bare - contested) | (owned & contested)
    if own_dated or unparsed - owned - doc_years.keys():
        primary = set()  # the own number is dated already, or an unreadable date may mark it
    if len(primary) == 1 and ISO_DATE_RE.fullmatch(doc_date):
        try:
            date.fromisoformat(doc_date)
        except ValueError:
            pass
        else:
            number = next(iter(primary))
            year = doc_date[:4]
            # A same-year dated number could be the note's own. Require an explicit label
            # before assigning that year to a different number.
            if number in owned or all(year not in years for years in doc_years.values()):
                doc_years.setdefault(number, set()).add(year)
    return Signals(fields, doc_years, unscoped)


def shared_signals(seed: Signals, candidate: Signals) -> dict[str, set[str]]:
    hits = {key: seed.fields[key] & candidate.fields[key] for key in SCORE}
    if hits["system"] and hits["domain_moc"]:
        hits["issue_pr"].update(seed.unscoped_refs & candidate.unscoped_refs)
    hits["document_number"] = {
        number for number in seed.document_years.keys() & candidate.document_years.keys()
        if seed.document_years[number] & candidate.document_years[number]
    }
    return hits


def markdown_paths(vault: Path):
    for root in NOTE_ROOTS:
        start = vault / root
        if start.is_symlink():
            continue
        for directory, dirs, files in os.walk(start):
            dirs[:] = [name for name in dirs if not name.startswith(".")]
            for name in files:
                path = Path(directory) / name
                if path.suffix == ".md" and not name.startswith(".") and not path.is_symlink():
                    yield path


def note_date(fm: str, path: Path) -> int:
    for value in (_fm_scalar(fm, "date"), _fm_scalar(fm, "date created"),
                  _fm_scalar(fm, "doc_date"), path.stem.lstrip("_")):
        match = re.match(r"(20\d{2})-?(\d{2})(?:-(\d{2}))?", value or "")
        if match:
            return int(match[1] + match[2] + (match[3] or "00"))
    return 0


def rank_candidates(vault: Path, text: str, source: Path | None, domain: str, limit: int):
    relative = source.relative_to(vault) if source and source.is_relative_to(vault) else None
    seed = extract(text, relative, domain)
    seed_path = nfc(relative.as_posix()) if relative else None
    rows = []
    for path in markdown_paths(vault):
        rel = path.relative_to(vault)
        display = nfc(rel.as_posix())
        if display == seed_path:
            continue
        if any(c in display for c in "#^|[]"):
            continue
        is_moc = rel.parts[0] == "_Wiki"
        when = 0
        if is_moc:
            stem = nfc(path.stem)
            if not stem.endswith(MOC_SUFFIX):
                continue
            moc = stem.removesuffix(MOC_SUFFIX)
            hits = {"domain_moc": {moc}} if moc in seed.fields["domain_moc"] else {}
        else:
            try:
                candidate = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            framing = FRONTMATTER_RE.match(candidate)
            if not framing or _fm_scalar(framing[1], "type") not in ("work", "change", "project"):
                continue
            if rel.parts[0] == "10_Areas" and not VaultPath(display).is_area_body:
                continue
            hits = shared_signals(seed, extract(candidate, rel))
            when = note_date(framing[1], rel)
        reasons = [{"kind": key, "values": sorted(values)} for key, values in hits.items() if values]
        if reasons:
            score = MOC_SCORE if is_moc else sum(SCORE[item["kind"]] for item in reasons)
            rows.append(((-score, -when, display), {
                "path": display, "link": f"[[{display[:-3]}]]", "score": score, "reasons": reasons,
            }))
    rows.sort(key=lambda item: item[0])
    return [row for _, row in rows[:limit]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", help="Markdown file, or - to read a draft from stdin")
    parser.add_argument("--vault", type=Path, default=Path.cwd(), help="vault root (default: cwd)")
    parser.add_argument("--domain", default="", help="known domain when the draft has no work tag yet")
    parser.add_argument("--limit", type=int, default=10, help="maximum candidates to return (default: 10)")
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be positive")
    vault = args.vault.resolve()
    if not vault.is_dir():
        parser.error("--vault must be an existing directory")
    source = None if args.note == "-" else Path(args.note).resolve()
    try:
        text = sys.stdin.buffer.read().decode("utf-8-sig") if source is None else source.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        parser.error(str(exc))
    candidates = rank_candidates(vault, text, source, args.domain, args.limit)
    output = json.dumps({"candidates": candidates}, ensure_ascii=False)
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
