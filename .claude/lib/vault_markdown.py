"""Source-numbered Markdown lines and Tasks checkboxes outside fenced examples."""
from __future__ import annotations

import re
from collections.abc import Iterator
from typing import NamedTuple

_FENCE = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})(.*)$")
_TASK = re.compile(r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)])\s+\[([ xX])\](?=\s|$)")


def lines_outside_fences(text: str, *, skip_lines: int = 0) -> Iterator[tuple[int, str]]:
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        if number <= skip_lines:
            continue
        match = _FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
        elif match:
            fence = match[1]
        else:
            yield number, line


class Task(NamedTuple):
    number: int
    line: str
    checked: bool
    body: str


def tasks(text: str) -> Iterator[Task]:
    for number, line in lines_outside_fences(text):
        match = _TASK.match(line)
        if match:
            yield Task(number, line, match[1] != " ", line[match.end():])
