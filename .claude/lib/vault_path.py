"""Normalize and classify vault paths without choosing a rule's scope."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path, PurePosixPath

NOTE_FOLDERS = ("10_Areas", "12_Projects", "11_Routines", "14_Changes", "20_Training")
CHANGE_KINDS = ("incident", "improvement")
HARNESS_DIRS = ("/.claude/", "/99_Template/", "/docs/")
ARCHIVE_DIR = "/90_Archive/"
META_FILES = ("backlog.md", "tasks.md", "AGENTS.md", "CLAUDE.md")
WORK_DIR_MARKER = "/_work"
HOOK_SKIP = (*HARNESS_DIRS, ARCHIVE_DIR, "/_Wiki/", "/_Sources/", "/01_Inbox/", WORK_DIR_MARKER,
             *META_FILES)


def _path_spelling(path, windows):
    value = str(path).replace("\\", "/")
    if windows and re.match(r"^/[A-Za-z](?:/|$)", value):
        return value[1].upper() + ":" + (value[2:] or "/")
    return value


def normalize_path(path, *, windows=os.name == "nt"):
    """Return NFC with forward slashes, preserving absolute or relative form."""
    return unicodedata.normalize("NFC", _path_spelling(path, windows))


def filesystem_path(path):
    """Translate separators for I/O while preserving the filename's Unicode spelling."""
    return Path(_path_spelling(path, os.name == "nt"))


def relative_path(path, root):
    """Resolve links before checking containment, retaining native filename spelling."""
    return filesystem_path(path).resolve().relative_to(filesystem_path(root).resolve())


class VaultPath:
    def __init__(self, path):
        self.text = normalize_path(path)
        self.posix = PurePosixPath(self.text)
        self._marked = "/" + self.text.lstrip("/")

    @property
    def is_markdown(self):
        return self.text.endswith(".md")

    def matches(self, patterns):
        """Match the scope markers used by a rule, including legacy filename fragments."""
        return any(pattern in self._marked for pattern in patterns)

    def matches_hook_exclusions(self, exclusions):
        """Match directory markers and exact metadata filenames for write-time rules."""
        for marker in exclusions:
            if marker == WORK_DIR_MARKER:
                if any(part.startswith(marker[1:]) for part in self.posix.parts[:-1]):
                    return True
            elif marker.endswith("/"):
                if marker in self._marked:
                    return True
            elif marker == self.posix.name:
                return True
        return False

    def parts_after(self, *folders):
        """Return the components after a directory sequence, or an empty tuple."""
        _, marker, tail = self._marked.partition("/" + "/".join(folders) + "/")
        return tuple(tail.split("/")) if marker and tail else ()

    @property
    def note_bearing(self):
        # Template frontmatter historically matches these folder names as substrings.
        return self.matches(NOTE_FOLDERS)

    @property
    def change_kinds(self):
        return tuple(kind for kind in CHANGE_KINDS if self.parts_after("14_Changes", kind))

    @property
    def is_area_body(self):
        parts = self.parts_after("10_Areas")
        if len(parts) < 2:
            return False
        return len(parts) == 2 or parts[-1] == f"_{parts[-2]}.md"

    @property
    def is_project_hub(self):
        if not self.parts_after("12_Projects") or self.posix.stem != "_" + self.posix.parent.name:
            return False
        container = self.posix.parent.parent
        return (container.name == "12_Projects"
                or (len(container.name) == 4 and container.name.isdigit()
                    and container.parent.name == "12_Projects"))
