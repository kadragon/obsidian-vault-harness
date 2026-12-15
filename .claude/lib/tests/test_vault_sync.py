"""Exercise the scheduler against two real local clones, never a live server."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vault_sync as vs

URL = "https://k-server.example.ts.net:10000/user/vault.git"


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


@pytest.fixture
def clones(tmp_path, monkeypatch):
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    origin = tmp_path / "origin.git"
    here = tmp_path / "here"
    other = tmp_path / "other"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", str(origin), str(here))
    (here / "note.md").write_text("start\n")
    shutil.copy(vs.ROOT / ".gitignore", here)
    git(here, "add", "-A")
    git(here, "commit", "-m", "seed")
    git(here, "push", "origin", "main")
    git(tmp_path, "clone", str(origin), str(other))
    return here, other


@pytest.fixture
def local(clones, monkeypatch):
    monkeypatch.setattr(vs, "check_destination", lambda root: None)
    return clones


def test_roundtrip_merge_and_noop(local):
    here, other = local
    git(here, "config", "pull.rebase", "true")
    git(here, "config", "pull.ff", "only")
    (other / "remote.md").write_text("other")
    vs.sync(other)
    (here / "note.md").unlink()
    (here / "new.md").write_text("mine")
    (here / ".env").write_text("private")
    vs.sync(here)
    merged = git(here, "rev-parse", "HEAD")
    assert len(git(here, "show", "-s", "--format=%P").split()) == 2
    assert vs.socket.gethostname() in git(here, "log", "-1", "--format=%s", "HEAD^1")
    assert (here / "remote.md").read_text() == "other"
    vs.sync(other)
    assert not (other / "note.md").exists()
    assert not (other / ".env").exists()
    assert (other / "new.md").read_text() == "mine"
    assert git(other, "rev-parse", "HEAD") == merged


def test_conflict_preserves_stages_until_resolved(local):
    here, other = local
    (here / "note.md").write_text("left\n")
    (other / "note.md").write_text("right\n")
    vs.sync(other)
    with pytest.raises(vs.Conflict):
        vs.sync(here)
    stages = git(here, "ls-files", "-u")
    assert stages and (here / ".git/MERGE_HEAD").exists()
    assert git(here, "show", ":2:note.md") == "left"
    assert git(here, "show", ":3:note.md") == "right"
    assert run(here).returncode == 2
    assert "SYNC STOPPED" in (here / ".git/vault-sync.log").read_text()
    assert git(here, "ls-files", "-u") == stages
    (here / "note.md").write_text("resolved\n")
    git(here, "add", "note.md")
    with pytest.raises(vs.Conflict):
        vs.sync(here)
    git(here, "commit", "--no-edit")
    vs.sync(here)
    vs.sync(other)
    assert (other / "note.md").read_text() == "resolved\n"


def run(root):
    script = root / ".claude/lib/vault_sync.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(vs.__file__, script)
    return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)


def test_lock_excludes_another_process_and_releases(clones):
    here, _ = clones
    with (here / ".git/vault-sync.lock").open("a+b") as lock:
        assert vs.acquire(lock)
        result = run(here)
        assert result.returncode == 0 and "Skipping" in result.stderr
    assert run(here).returncode == 1  # no pinned destination


def test_branch_and_interrupted_rebase_stop_before_staging(local):
    here, _ = local
    git(here, "checkout", "-b", "feature")
    (here / "draft.md").write_text("draft")
    with pytest.raises(RuntimeError, match="main"):
        vs.sync(here)
    git(here, "checkout", "main")
    (here / ".git/rebase-merge").mkdir()
    with pytest.raises(vs.Conflict):
        vs.sync(here)
    assert git(here, "diff", "--cached", "--name-only") == ""


def test_destination_gate_before_add(clones):
    here, _ = clones
    (here / "private.md").write_text("private")
    public = "https://github.com/example/vault.git"
    git(here, "remote", "set-url", "origin", public)
    git(here, "config", "vault.syncUrl", public)
    with pytest.raises(RuntimeError, match="Refusing sync"):
        vs.sync(here)
    git(here, "config", "vault.syncUrl", URL)
    git(here, "remote", "set-url", "origin", URL)
    git(here, "remote", "set-url", "--push", "origin", URL)
    git(here, "remote", "set-url", "--add", "--push", "origin", public)
    with pytest.raises(RuntimeError, match="Refusing sync"):
        vs.sync(here)
    git(here, "config", "--unset-all", "remote.origin.pushurl")
    git(here, "config", "lfs.pushurl", public)
    with pytest.raises(RuntimeError, match="LFS"):
        vs.sync(here)
    assert git(here, "diff", "--cached", "--name-only") == ""


def test_ordinary_ignores_and_lfs(clones):
    here, _ = clones
    shutil.copy(vs.ROOT / ".gitattributes", here)
    for rel in (".env.local", ".mcp.json", ".claudian/x", ".antigravitycli/x",
                ".claude/settings.local.json",
                ".obsidian/plugins/text-extractor/cache/a", ".smart-connections/x",
                ".obsidian/plugins/demo/data-backup-v1.json", ".obsidian/plugins/demo/states.json",
                ".obsidian/plugins/demo/reference-files/cache.json",
                ".obsidian/plugins/demo/reference-files/states.json",
                "a/.collection.lock", "a/1-2/3.part", "a/note.md.homepage-tmp",
                "_Wiki/.status-sync-log.lock", "a/.status-sync-12", "a/.dispatch-345",
                ".obsidian/workspace-mobile.json", ".stfolder", ".stignore-shared",
                ".stversions/n", ".worktrees/other/n.md", ".trash/n", "a/~$file.xlsx",
                "a/.~lock.test", "a/b.sync-conflict-1.md", "a/tmp/x", "a/__pycache__/x"):
        assert git(here, "check-ignore", "--", rel) == rel
    for rel in ("90_Archive/a.md", "_Wiki/b.base", "01_Inbox/file.PDF", ".obsidian/app.json",
                ".obsidian/plugins/demo/data.json"):
        p = here / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("sample")
        assert rel in git(here, "ls-files", "--others", "--exclude-standard")
    for ext in ("PDF", "hWpX", "xls", "png", "pptm", "pia", "mp4", "bak"):
        assert git(here, "check-attr", "filter", "--", "a." + ext).endswith(": lfs")


def test_stale_submodule_cannot_revert_remote_gitlink(local, tmp_path):
    here, other = local
    upstream = tmp_path / "upstream"
    rel = "_Sources/한국교원대학교-규정집"
    git(tmp_path, "init", "-b", "main", str(upstream))
    git(upstream, "commit", "--allow-empty", "-m", "first")
    git(other, "-c", "protocol.file.allow=always", "submodule", "add", str(upstream), rel)
    git(other, "commit", "-m", "submodule")
    vs.sync(other)
    vs.sync(here)
    git(here, "-c", "protocol.file.allow=always", "submodule", "update", "--init")
    git(upstream, "commit", "--allow-empty", "-m", "second")
    git(other / rel, "pull", "origin", "main")
    git(other, "add", rel)
    git(other, "commit", "-m", "update gitlink")
    vs.sync(other)
    git(here, "config", "fetch.recurseSubmodules", "false")
    vs.sync(here)
    (here / "local.md").write_text("local")
    vs.sync(here)
    assert git(here, "rev-parse", f"HEAD:{rel}") == git(upstream, "rev-parse", "HEAD")
    assert git(here, "show", "HEAD:local.md") == "local"


def test_uploads_lfs_objects_with_unrelated_pre_push_hook(local):
    here, other = local
    for repo in (here, other):
        git(repo, "lfs", "install", "--local", "--skip-repo")
    hook = here / ".git/hooks/pre-push"
    hook.write_text("#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    shutil.copy(vs.ROOT / ".gitattributes", here)
    data = b"\0attachment"
    (here / "test.hwpx").write_bytes(data)
    vs.sync(here)
    assert git(here, "show", "HEAD:test.hwpx").startswith("version https://git-lfs")
    vs.sync(other)
    assert (other / "test.hwpx").read_bytes() == data
    git(other, "lfs", "fsck")
