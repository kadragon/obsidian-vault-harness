#!/usr/bin/env python3
# PostToolUse hook (Write|Edit): project hub length advisory.
# A project hub is `12_Projects/.../{folder}/_{folder}.md`. When it grows past
# MAX_LINES, suggest the project-restructure skill (split into stage notes).
# Advisory only — never blocks.
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
from hook_io import run_standalone
from vault_path import HOOK_SKIP, VaultPath, filesystem_path

MAX_LINES = 120


def check(fp, tool_name=None):
    if not fp:
        return None
    path = VaultPath(fp)
    if not path.is_markdown or path.matches_hook_exclusions(HOOK_SKIP) or not path.is_project_hub:
        return None

    try:
        with filesystem_path(fp).open(encoding="utf-8") as f:
            lines = sum(1 for _ in f)
    except (OSError, UnicodeDecodeError):
        return None

    if lines <= MAX_LINES:
        return None

    return (f"[프로젝트 허브 길이] {path.posix.name} — {lines}줄 (기준 {MAX_LINES}줄 초과). "
            "완료 단계의 진행 기록을 단계 노트로 나누려면 project-restructure 스킬을 제안할 것. "
            "사용자 승인 없이 분리하지 말 것.")


if __name__ == "__main__":
    sys.exit(run_standalone(check))
