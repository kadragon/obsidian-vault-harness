#!/usr/bin/env python3
"""Scan 10_Areas and 14_Changes for notes with frontmatter `status: open`
and classify completion.

The two folders use different templates:

  10_Areas  — 업무사안/개선 노트
              todo:    ## 할 일
              context: ## 현황
              result:  ## 처리 결과

  14_Changes — improvement/incident 기록
              todo:    ## 🏷 Todo
              context: ## 📡 수정 사유
              result:  ## 🛠 주요 코드    (code block filled ⇒ work done)

Default stdout (compact JSON, token-lean for the orchestrator):
{
  "auto_close": [ {path} ],
  "review":     [ {path, result_filled} ],
  "keep_open_count": N,
  "review_bundle": ".claude/.cache/status-sync-review.jsonl" | null
}

When the `review` bucket is non-empty, scan.py also writes a JSONL bundle
with context and todo excerpts for each review note, so the
status-judge sub-agent can judge the whole batch in one call without
Read-ing the source notes itself.

Flags:
  --full   include every field on every note (debug only; not token-lean)
"""
from __future__ import annotations
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

VAULT = Path(__file__).resolve().parents[4]

# Match physical line boundaries without splitting a CRLF pair.
LINE_START = r"(?:\A|(?<=\n)|(?<=\r)(?!\n))"
LINE_END = r"(?=\r|(?<!\r)\n|\Z)"
HSPACE = r"[^\S\r\n]"
LEVEL_TWO = rf"##{HSPACE}+"
LEVEL_TWO_END = rf"##(?:{HSPACE}|{LINE_END})"
FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
STATUS_RE = re.compile(r"^status:\s*open\s*$", re.MULTILINE)
# Optional `>` prefix so checkboxes nested in a `> [!todo]` callout count too.
OPEN_BOX = re.compile(r"^\s*>?\s*-\s*\[\s\]", re.MULTILINE)
DONE_BOX = re.compile(r"^\s*>?\s*-\s*\[x\]", re.MULTILINE | re.IGNORECASE)
# A callout marker line, e.g. `[!success]- 처리 결과` (after the `>` is stripped).
CALLOUT_MARKER = re.compile(r"\[![^\]]+\][+-]?")
FENCE_LINE = re.compile(r" {0,3}(`{3,}|~{3,})([^\r\n]*)")
COMMENT_START = re.compile(r" {0,3}<!--")
PHYSICAL_LINE = re.compile(r"([^\r\n]*)(\r\n?|\n|\Z)")
FENCE_MASK = "\0"

EXCERPT_CHARS = 800


def _section_pattern(body_pat: str) -> re.Pattern:
    # Capture the body at its original offsets for byte-preserving edits.
    return re.compile(
        rf"(?:\A\ufeff|{LINE_START}){LEVEL_TWO}{body_pat}{HSPACE}*{LINE_END}"
        rf"(.*?)(?={LINE_START}{LEVEL_TWO_END}|\Z)",
        re.DOTALL,
    )


def _section_re(heading: str) -> re.Pattern:
    # Match a level-2 heading whose trimmed text equals `heading` (ignoring
    # surrounding whitespace/emoji spacing), and capture until the next `## `
    # or EOF.
    esc = re.escape(heading).replace(r"\ ", rf"{HSPACE}+")
    return _section_pattern(esc)


def _section_re_any(body_pat: str) -> re.Pattern:
    # Like `_section_re` but takes a raw regex body alternation and tolerates a
    # leading emoji/symbol cluster (🏷 📡 🛠 ✔ ⚙ …). 14_Changes notes accumulated
    # many heading variants across years (`할 일`/`🏷 Todo`, `처리 결과`/`🛠 주요
    # 코드`/`✔ 처리 방안`); existing notes are immutable (GP#1) so the parser
    # matches old and new forms alike.
    return _section_pattern(rf"(?:[^\w\s]{HSPACE}*)*(?:{body_pat})")


@dataclass(frozen=True)
class Profile:
    name: str           # label in output (not used by orchestrator)
    root: Path          # folder to scan
    todo: re.Pattern    # todo section
    context: re.Pattern # context excerpt for judge (현황 / 수정 사유)
    result: re.Pattern  # result section (처리 결과 / 주요 코드)


AREAS = Profile(
    name="areas",
    root=VAULT / "10_Areas",
    todo=_section_pattern(rf"할{HSPACE}*일"),
    context=_section_re("현황"),
    result=_section_re("처리 결과"),
)
CHANGES = Profile(
    name="changes",
    root=VAULT / "14_Changes",
    # Alternations cover both the current template headings (할 일 / 수정
    # 사유 / 처리 결과) and legacy emoji variants still in 14_Changes.
    todo=_section_re_any(rf"할{HSPACE}*일|Todo"),
    context=_section_re_any(rf"수정{HSPACE}*사유|발생{HSPACE}*정보"),
    result=_section_re_any(rf"처리{HSPACE}*결과|처리{HSPACE}*방안|주요{HSPACE}*코드"),
)
PROFILES = [AREAS, CHANGES]


def profile_for_path(path: Path, vault: Path) -> Profile:
    for profile in PROFILES:
        if path.is_relative_to(vault / profile.root.name):
            return profile
    # Apply has also accepted notes outside the scanned folders. The changes
    # profile includes both heading forms accepted there by the legacy writer.
    return CHANGES


def todo_sections(profile: Profile, text: str, start: int = 0) -> Iterator[re.Match[str]]:
    """Match real todo sections while retaining their offsets in the note."""
    visible = [text[:start]]
    delimiter = ""
    comment = False
    for line in PHYSICAL_LINE.finditer(text, start):
        content, ending = line.groups()
        fence = FENCE_LINE.fullmatch(content)
        if delimiter:
            visible.append(FENCE_MASK * len(content) + ending)
            if fence and fence[1].startswith(delimiter) and not fence[2].strip():
                delimiter = ""
        elif comment or COMMENT_START.match(content):
            visible.append(FENCE_MASK * len(content) + ending)
            comment = "-->" not in content
        elif fence and (fence[1][0] == "~" or "`" not in fence[2]):
            delimiter = fence[1]
            visible.append(FENCE_MASK * len(content) + ending)
        else:
            visible.append(line.group())
    return profile.todo.finditer("".join(visible), start)


def _truncate_excerpt(text: str) -> str:
    return text[:EXCERPT_CHARS].rstrip() + " …" if len(text) > EXCERPT_CHARS else text


def _excerpt(section_re: re.Pattern, body: str) -> str:
    m = section_re.search(body)
    if not m:
        return ""
    return _truncate_excerpt(m.group(1).strip())


def _result_filled(section_re: re.Pattern, body: str) -> bool:
    m = section_re.search(body)
    if not m:
        return False
    text = m.group(1)
    # Strip fenced code blocks of *only* whitespace; keep blocks with any
    # non-whitespace content. For 14_Changes "주요 코드", a filled fenced
    # block is the main signal that the work was done.
    meaningful: list[str] = []
    for ln in text.splitlines():
        s = ln.strip()
        # Unwrap a callout quote prefix so an empty `> [!success]-` scaffold
        # does not read as filled work.
        if s.startswith(">"):
            s = s.lstrip(">").strip()
        if not s or s == "-":
            continue
        # Skip the callout title line itself (e.g. `[!success]- 처리 결과`).
        if CALLOUT_MARKER.match(s):
            continue
        # Skip bare fence delimiters but count language-tagged ones as
        # signal only if other lines exist — they do, since the fenced
        # body lines also arrive here.
        if re.fullmatch(r"`{3,}[\w+-]*", s):
            continue
        meaningful.append(s)
    return bool(meaningful)


def classify(path: Path, profile: Profile) -> dict | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = FM_RE.match(text)
    if not m or not STATUS_RE.search(m.group(1)):
        return None

    body = text[m.end():]
    open_n = done_n = 0
    excerpts = []
    for todo_block in todo_sections(profile, body):
        todo_text = todo_block.group(1)
        open_n += len(OPEN_BOX.findall(todo_text))
        done_n += len(DONE_BOX.findall(todo_text))
        excerpts.append(todo_text.replace(FENCE_MASK, "").strip())

    return {
        "path": str(path.relative_to(VAULT)),
        "profile": profile.name,
        "todo_open": open_n,
        "todo_done": done_n,
        "result_filled": _result_filled(profile.result, body),
        "status_excerpt": _excerpt(profile.context, body),
        "todo_excerpt": _truncate_excerpt("\n\n".join(filter(None, excerpts))),
    }


def bucket(info: dict) -> str:
    if info["todo_open"] > 0:
        return "keep_open"
    all_done = info["todo_done"] > 0 and info["todo_open"] == 0
    if all_done and info["result_filled"]:
        return "auto_close"
    if all_done or info["result_filled"]:
        return "review"
    return "keep_open"


BUNDLE_PATH = VAULT / ".claude" / ".cache" / "status-sync-review.jsonl"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    full = "--full" in sys.argv[1:]
    out = {"auto_close": [], "review": [], "keep_open": []}
    for profile in PROFILES:
        if not profile.root.exists():
            continue
        for path in sorted(profile.root.rglob("*.md")):
            info = classify(path, profile)
            if info is None:
                continue
            out[bucket(info)].append(info)

    bundle_rel = None
    if out["review"]:
        BUNDLE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with BUNDLE_PATH.open("w", encoding="utf-8") as f:
            for x in out["review"]:
                f.write(json.dumps({
                    "path": x["path"],
                    "profile": x["profile"],
                    "status_excerpt": x["status_excerpt"],
                    "todo_excerpt": x["todo_excerpt"],
                }, ensure_ascii=False) + "\n")
        bundle_rel = str(BUNDLE_PATH.relative_to(VAULT))
    elif BUNDLE_PATH.exists():
        BUNDLE_PATH.unlink()

    if not full:
        compact = {
            "auto_close": [{"path": x["path"]} for x in out["auto_close"]],
            "review": [
                {"path": x["path"], "result_filled": x["result_filled"]}
                for x in out["review"]
            ],
            "keep_open_count": len(out["keep_open"]),
            "review_bundle": bundle_rel,
        }
        json.dump(compact, sys.stdout, ensure_ascii=False, indent=2)
    else:
        full_out = {**out, "review_bundle": bundle_rel}
        json.dump(full_out, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
