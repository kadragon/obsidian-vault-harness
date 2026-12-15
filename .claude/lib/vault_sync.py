#!/usr/bin/env python3
"""One scheduled vault sync. Run from the primary checkout after cutover."""
from __future__ import annotations

import logging
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORGEJO = re.compile(r"https://k-server\.[a-z0-9-]+\.ts\.net:10000/[\w.-]+/[\w.-]+\.git")
OPERATIONS = ("MERGE_HEAD", "REBASE_HEAD", "rebase-merge", "rebase-apply",
              "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "BISECT_START")


class Conflict(RuntimeError):
    pass


def git(root: Path, *args: str, ok=(0,)) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True,
        encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
    )
    if result.returncode not in ok:
        # Remote errors may contain credentials or private paths.
        raise RuntimeError(f"git {args[0]} failed ({result.returncode}). Check git status and retry manually.")
    return result.stdout.strip()


def check_destination(root: Path) -> None:
    # Pin the exact private clone URL outside version control, including the owner.
    url = git(root, "config", "--local", "--get-all", "vault.syncUrl", ok=(0, 1))
    if not FORGEJO.fullmatch(url) or any(
        git(root, "remote", "get-url", "--all", *flags, "origin") != url
        for flags in ((), ("--push",))
    ):
        raise RuntimeError("Refusing sync. Pin vault.syncUrl to the sole Forgejo fetch and push URL.")
    if (root / ".lfsconfig").exists() or git(
        root, "config", "--get-regexp", r"^(lfs\.(push)?url|remote\.origin\.lfs(push)?url)$", ok=(0, 1)
    ):
        raise RuntimeError("Refusing an LFS endpoint override.")
    if git(root, "config", "--get", "filter.lfs.process", ok=(0, 1)) != "git-lfs filter-process":
        raise RuntimeError("Run git lfs install before syncing.")
    git(root, "lfs", "version")
    git(root, "rev-parse", "--verify", "refs/remotes/origin/main")


def check_operation(root: Path) -> None:
    if any((root / ".git" / name).exists() for name in OPERATIONS) or git(root, "ls-files", "-u"):
        raise Conflict("SYNC STOPPED. Resolve the unfinished Git operation first. See git status and docs/vault-sync.md.")


def sync(root: Path) -> None:
    check_operation(root)
    if git(root, "branch", "--show-current") != "main":
        raise RuntimeError("Expected the primary main checkout.")
    check_destination(root)
    git(root, "add", "-A", "--", ".", ":(exclude,top,literal)_Sources/한국교원대학교-규정집")
    if git(root, "diff", "--cached", "--name-only"):
        git(root, "commit", "-m", f"[DOCS] Sync vault from {socket.gethostname()}")
    try:
        git(root, "pull", "--no-rebase", "--ff", "--no-edit", "--no-autostash", "origin", "main")
    except RuntimeError:
        # Leave the merge and its stages intact for human resolution.
        check_operation(root)
        raise
    git(root, "lfs", "push", "origin", "main")
    git(root, "push", "origin", "refs/heads/main:refs/heads/main")


def acquire(lock) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        return False
    return True


def main(root: Path = ROOT) -> int:
    metadata = root / ".git"
    if not metadata.is_dir():
        print("Run only in the primary vault checkout.", file=sys.stderr)
        return 1
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(metadata / "vault-sync.log", encoding="utf-8")],
    )
    try:
        # Closing the descriptor releases the OS lock, including after a crash.
        with (metadata / "vault-sync.lock").open("a+b") as lock:
            if not acquire(lock):
                logging.info("Another sync is running. Skipping.")
                return 0
            sync(root)
    except Conflict as exc:
        logging.error("%s", exc)
        return 2
    except (OSError, RuntimeError) as exc:
        logging.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
