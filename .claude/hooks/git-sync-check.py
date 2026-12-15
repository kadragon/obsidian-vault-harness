#!/usr/bin/env python3
"""SessionStart hook. Report divergence without changing HEAD, index or files."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REMOTE_REF = "origin/main"


def git(repo: Path, *args: str, timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=repo,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def emit(message: str) -> None:
    print(json.dumps({
        "systemMessage": message,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": message,
        },
    }))


def check(repo: Path) -> str:
    if git(repo, "rev-parse", "--is-inside-work-tree").returncode != 0:
        return ""
    if git(repo, "symbolic-ref", "--short", "HEAD").stdout.strip() != "main":
        return ""

    try:
        fetch = git(repo, "fetch", "--quiet", "origin")
    except subprocess.TimeoutExpired:
        return "[git-sync] git fetch 시간 초과 — 원격 동기화 상태 미확인. 커밋 전 `git fetch` 후 `git status -sb` 확인."
    if fetch.returncode != 0:
        return "[git-sync] git fetch 실패 — 원격 연결과 인증 상태를 확인하세요."

    counts = git(repo, "rev-list", "--left-right", "--count", f"HEAD...{REMOTE_REF}")
    if counts.returncode != 0:
        return ""
    ahead, behind = (int(n) for n in counts.stdout.split())

    if ahead == 0 and behind == 0:
        return ""

    state = "갈라짐" if ahead and behind else ("뒤처짐" if behind else "푸시 대기")
    staged = " 스테이징된 변경이 있습니다." if git(repo, "diff", "--cached", "--quiet").returncode else ""
    return (
        f"[git-sync] main {state} (로컬 전용 {ahead}커밋 · 원격 전용 {behind}커밋).{staged} "
        "git status와 .git/vault-sync.log를 확인하세요. 복구 절차는 docs/vault-sync.md에 있습니다."
    )


def main() -> int:
    try:
        sys.stdin.read()
    except OSError:
        pass
    repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
    try:
        message = check(repo)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        message = f"[git-sync] 동기화 검사 오류: {exc}"
    if message:
        emit(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
