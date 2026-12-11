"""Recognize status-sync frontmatter and sections while retaining source offsets."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Match physical line boundaries without splitting a CRLF pair.
LINE_START = r"(?:\A|(?<=\n)|(?<=\r)(?!\n))"
LINE_END = r"(?=\r|(?<!\r)\n|\Z)"
HSPACE = r"[^\S\r\n]"
NEWLINE = re.compile(r"(?:\r\n?|\n)")
_FRONTMATTER = re.compile(
    rf"\A\ufeff?---{NEWLINE.pattern}(?P<fields>.*?){LINE_START}---{NEWLINE.pattern}",
    re.DOTALL,
)
_OPEN_STATUS = re.compile(rf"{LINE_START}status:\s*open{HSPACE}*{LINE_END}")
_MODIFIED = re.compile(rf"{LINE_START}date modified:[^\r\n]*")
LEVEL_TWO = rf"##{HSPACE}+"
LEVEL_TWO_END = rf"##(?:{HSPACE}|{LINE_END})"
OPEN_BOX = re.compile(r"^\s*>?\s*-\s*\[\s\]", re.MULTILINE)
DONE_BOX = re.compile(r"^\s*>?\s*-\s*\[x\]", re.MULTILINE | re.IGNORECASE)
FENCE_LINE = re.compile(r" {0,3}(`{3,}|~{3,})([^\r\n]*)")
COMMENT_START = re.compile(r" {0,3}<!--")
PHYSICAL_LINE = re.compile(r"([^\r\n]*)(\r\n?|\n|\Z)")
FENCE_MASK = "\0"
_CALLOUT_MARKER = re.compile(r"\[![^\]]+\][+-]?")


@dataclass(frozen=True)
class Frontmatter:
    _text: str
    _match: re.Match

    @property
    def body_start(self) -> int:
        return self._match.end()

    @property
    def is_open(self) -> bool:
        return _OPEN_STATUS.search(self._match["fields"]) is not None

    def with_closed_status(self, modified_at: str) -> str:
        fields = _OPEN_STATUS.sub("status: closed", self._match["fields"], count=1)
        fields = _MODIFIED.sub(f"date modified: {modified_at}", fields, count=1)
        start, end = self._match.span("fields")
        return self._text[:start] + fields + self._text[end:]


def _frontmatter(text: str) -> Frontmatter | None:
    match = _FRONTMATTER.match(text)
    return Frontmatter(text, match) if match else None


def _section_pattern(body_pat: str) -> re.Pattern:
    return re.compile(
        rf"(?:\A\ufeff|{LINE_START}){LEVEL_TWO}{body_pat}{HSPACE}*{LINE_END}"
        rf"(.*?)(?={LINE_START}{LEVEL_TWO_END}|\Z)",
        re.DOTALL,
    )


def _section_re(heading: str) -> re.Pattern:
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
    folder: str          # folder to scan
    _todo: re.Pattern    # todo section
    _context: re.Pattern
    _result: re.Pattern
    _todo_fallback: re.Pattern | None = None
    # Read as tasks beside `_todo`, but never chosen for task insertion.
    _todo_alias: re.Pattern | None = None


AREAS = Profile(
    name="areas",
    folder="10_Areas",
    _todo=_section_pattern(rf"할{HSPACE}*일"),
    _context=_section_re("현황"),
    _result=_section_re("처리 결과"),
    # docs/enforcement.md: `해결 방안` (often `## 🛠 해결 방안`) is an accepted 할 일 alias.
    _todo_alias=_section_re_any(rf"해결{HSPACE}*방안"),
)
CHANGES = Profile(
    name="changes",
    folder="14_Changes",
    _todo=_section_re_any(rf"할{HSPACE}*일|Todo"),
    _context=_section_re_any(
        rf"수정{HSPACE}*사유|발생{HSPACE}*정보|(?:오류{HSPACE}*)?발생일{HSPACE}*/[^\r\n]*"
    ),
    _result=_section_re_any(rf"처리{HSPACE}*결과|처리{HSPACE}*방안|주요{HSPACE}*코드"),
    _todo_fallback=_section_re_any(rf"처리{HSPACE}*방안"),
)
PROFILES = [AREAS, CHANGES]


def profile_for_path(path: Path, vault: Path) -> Profile:
    for profile in PROFILES:
        if path.is_relative_to(vault / profile.folder):
            return profile
    # Apply has also accepted notes outside the scanned folders. The changes
    # profile includes both heading forms accepted there by the legacy writer.
    return CHANGES


@dataclass(frozen=True)
class TodoSection:
    body_start: int
    body_end: int
    _visible_text: str
    _source: str

    def _checkbox_text(self) -> str:
        return self._visible_text.replace("\r\n", "\n").replace("\r", "\n")

    @property
    def open_count(self) -> int:
        return len(OPEN_BOX.findall(self._checkbox_text()))

    @property
    def done_count(self) -> int:
        return len(DONE_BOX.findall(self._checkbox_text()))

    @property
    def _has_callout(self) -> bool:
        return any(line.lstrip().startswith("> [!") for line in self._visible_text.splitlines())

    @property
    def excerpt(self) -> str:
        return self._visible_text.replace(FENCE_MASK, "").strip()

    def with_added_task(self, todo: str, *, created_on: str, due: str | None) -> str:
        """Return the source note with a task appended to this section."""
        section_body = self._source[self.body_start:self.body_end]
        body = section_body.rstrip("\r\n")
        if not body:
            body = re.sub(r"\r\n\Z|[\r\n]\Z", "", section_body)
        separator = (
            NEWLINE.match(section_body, len(body))
            or NEWLINE.search(section_body)
            or NEWLINE.search(self._source)
        )
        newline = separator.group() if separator else "\n"
        prefix = "> " if self._has_callout else ""
        todo_text = NEWLINE.sub(newline, todo.strip())
        line = f"{prefix}- [ ] {todo_text} ➕ {created_on}"
        if due is not None:
            line += f" 📅 {due}"
        # Preserve a single blank line between the new item and the next section.
        new_body = body + newline + line + newline * 2
        return self._source[:self.body_start] + new_body + self._source[self.body_end:]


def _visible_markdown(text: str, start: int = 0, *, keep_code: bool = False) -> str:
    """Mask comments and, unless requested, fenced code while keeping source offsets."""
    visible = [text[:start]]
    delimiter = ""
    comment = False
    for line in PHYSICAL_LINE.finditer(text, start):
        content, ending = line.groups()
        fence = FENCE_LINE.fullmatch(content)
        if delimiter:
            if fence and fence[1].startswith(delimiter) and not fence[2].strip():
                delimiter = ""
            visible.append(line.group() if keep_code else FENCE_MASK * len(content) + ending)
        elif comment or COMMENT_START.match(content):
            hidden, closer, suffix = content.partition("-->")
            visible.append(FENCE_MASK * (len(hidden) + len(closer)) + suffix + ending)
            comment = not closer
        elif fence and (fence[1][0] == "~" or "`" not in fence[2]):
            delimiter = fence[1]
            visible.append(line.group() if keep_code else FENCE_MASK * len(content) + ending)
        else:
            visible.append(line.group())
    return "".join(visible)


def _todo_sections(
    profile: Profile, text: str, visible: str, start: int = 0, *, legacy: bool = True,
) -> list[TodoSection]:
    matches = list(profile._todo.finditer(visible, start))
    if not matches and legacy and profile._todo_fallback is not None:
        matches = list(profile._todo_fallback.finditer(visible, start))
    if legacy and profile._todo_alias is not None:
        matches = sorted(
            matches + list(profile._todo_alias.finditer(visible, start)),
            key=lambda match: match.start(),
        )
    return [
        TodoSection(match.start(1), match.end(1), match.group(1), text) for match in matches
    ]


def _has_result_text(section: str, *, skip_tasks: bool = False) -> bool:
    in_task = False
    for line in _visible_markdown(section, keep_code=True).replace(FENCE_MASK, "").splitlines():
        if skip_tasks:
            if OPEN_BOX.match(line) or DONE_BOX.match(line):
                in_task = True
                continue
            if in_task and (not line.strip() or line[0] in " \t"):
                continue
            in_task = False
        content = line.strip().lstrip(">").strip()
        if (content and content != "-" and not _CALLOUT_MARKER.match(content)
                and not FENCE_LINE.fullmatch(content)):
            return True
    return False


def _review_sections(
    profile: Profile, body: str, visible: str, task_starts: set[int],
) -> tuple[str, bool]:
    match = profile._context.search(visible)
    context = ""
    if match:
        start, end = match.span(1)
        context = _visible_markdown(body[start:end], keep_code=True).replace(FENCE_MASK, "").strip()

    for result in profile._result.finditer(visible):
        start, end = result.span(1)
        if _has_result_text(body[start:end], skip_tasks=start in task_starts):
            return context, True
    return context, False


@dataclass(frozen=True)
class ReviewEvidence:
    todo_open: int
    todo_done: int
    todo_excerpt: str
    context: str
    result_filled: bool


class StatusNote:
    """Interpret a status-sync note while retaining its original text for edits."""

    def __init__(self, text: str, profile: Profile):
        self._text = text
        self._profile = profile
        self.metadata = _frontmatter(text)
        self._body_start = self.metadata.body_start if self.metadata else 0

    def _editable_tasks(self, *, legacy: bool = True) -> list[TodoSection]:
        visible = _visible_markdown(self._text, self._body_start)
        return _todo_sections(
            self._profile, self._text, visible, self._body_start, legacy=legacy,
        )

    def has_open_tasks(self) -> bool:
        return any(section.open_count for section in self._editable_tasks())

    def first_task_section(self) -> TodoSection | None:
        return next(iter(self._editable_tasks(legacy=False)), None)

    def review_evidence(self) -> ReviewEvidence:
        # Scans recognize a leading BOM in the body. Edits match at source offsets.
        body = self._text[self._body_start:]
        visible = _visible_markdown(body)
        tasks = _todo_sections(self._profile, body, visible)
        context, result_filled = _review_sections(
            self._profile, body, visible, {section.body_start for section in tasks},
        )
        return ReviewEvidence(
            todo_open=sum(section.open_count for section in tasks),
            todo_done=sum(section.done_count for section in tasks),
            todo_excerpt="\n\n".join(filter(None, (section.excerpt for section in tasks))),
            context=context,
            result_filled=result_filled,
        )
