"""Recovery reports survive partial closure and never overwrite prior evidence."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import scan
from note_sections import AREAS, profile_for_path

SPEC = importlib.util.spec_from_file_location(
    "status_apply_recovery", SCRIPTS / "apply.py"
)
apply = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(apply)


def note(vault: Path, name: str, status: str = "open") -> Path:
    path = vault / "10_Areas" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nstatus: {status}\ndate modified: 2026-01-01\n---\n# Work\n")
    return path


def records(report: Path) -> list[dict]:
    return [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("command", ["close", "add-todo"])
def test_concurrent_edit_survives_update(tmp_path, monkeypatch, capsys, command):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    target = note(tmp_path, "note.md")
    target.write_bytes(target.read_bytes() + "## 할 일\n".encode())
    concurrent = target.read_bytes() + b"Another editor's change\n"
    fsync = os.fsync

    def edit_during_flush(fd):
        fsync(fd)
        target.write_bytes(concurrent)

    monkeypatch.setattr(apply.os, "fsync", edit_during_flush)
    args = ["Follow up"] if command == "add-todo" else []
    assert apply.main(["apply.py", command, "10_Areas/note.md", *args]) == 1
    assert "note changed during update" in capsys.readouterr().out
    assert target.read_bytes() == concurrent
    assert not list(target.parent.glob(".status-sync-*"))


@pytest.mark.parametrize("command", ["close", "add-todo"])
def test_note_replace_failure_preserves_original(tmp_path, monkeypatch, capsys, command):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    rel = "10_Areas/note.md"
    target = note(tmp_path, "note.md")
    original = "\ufeff---\r\nstatus: open\r\n---\r\n## 할 일\r\n\r\n- [x] 기존\r\n".encode("utf-8")
    target.write_bytes(original)
    report = tmp_path / "close.jsonl"
    marker = b"status: closed" if command == "close" else b"- [ ] Follow up"
    replacements = []

    def fail_replace(source, destination):
        assert Path(source).parent == target.parent
        assert marker in Path(source).read_bytes()
        assert Path(destination) == target
        replacements.append(source)
        raise PermissionError("note is locked")

    monkeypatch.setattr(apply.os, "replace", fail_replace)
    options = ["--report", str(report)] if command == "close" else ["Follow up"]

    assert apply.main(["apply.py", command, rel, *options]) == 1
    assert len(replacements) == 1
    assert f"ERR {command} {rel}  — note is locked" in capsys.readouterr().out
    assert target.read_bytes() == original
    assert list(target.parent.iterdir()) == [target]
    if command == "close":
        assert [row["event"] for row in records(report)] == ["planned", "failed"]


@pytest.mark.skipif(os.name != "nt", reason="Windows file ACLs")
@pytest.mark.parametrize("command", ["close", "add-todo"])
def test_replace_preserves_windows_acl(tmp_path, monkeypatch, command):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    rel = "10_Areas/note.md"
    target = note(tmp_path, "note.md")
    target.write_text("---\nstatus: open\n---\n## 할 일\n- [x] Done\n", encoding="utf-8")
    # Disable inheritance and deny read to the built-in Guests group.
    subprocess.run(["icacls", str(target), "/inheritance:d", "/deny",
                    "*S-1-5-32-546:(R)"], check=True, capture_output=True)

    def acl(path):
        result = subprocess.check_output(["icacls", path.name], cwd=path.parent)
        return [line.strip() for line in result[len(path.name):].splitlines()[:-2]]

    expected = acl(target)
    replace = os.replace
    copy_security = apply.copy_file_security

    def copy_before_writing(source, destination):
        assert destination.stat().st_size == 0
        copy_security(source, destination)

    def check_acl(source, destination):
        assert acl(source) == expected
        replace(source, destination)

    monkeypatch.setattr(apply, "copy_file_security", copy_before_writing)
    monkeypatch.setattr(apply.os, "replace", check_acl)
    options = ["Follow up"] if command == "add-todo" else []
    assert apply.main(["apply.py", command, rel, *options]) == 0
    assert acl(target) == expected


@pytest.mark.skipif(os.name != "nt", reason="Windows file ACLs")
def test_security_copy_failure_leaves_original(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    target = note(tmp_path, "note.md")
    original = target.read_bytes()

    def fail(source, destination):
        assert destination.stat().st_size == 0
        raise PermissionError("cannot read note permissions")

    monkeypatch.setattr(apply, "copy_file_security", fail)
    assert apply.main(["apply.py", "close", "10_Areas/note.md"]) == 1
    assert "ERR close 10_Areas/note.md  — cannot read note permissions" in capsys.readouterr().out
    assert target.read_bytes() == original
    assert list(target.parent.iterdir()) == [target]


def test_changes_profile_skips_long_symbol_prefix():
    subprocess.run(
        [sys.executable, "-c",
         "from note_sections import CHANGES, StatusNote; "
         "body = '### Todo\\n- [ ] Subheading\\n## ' + '-' * 64 + '\\n## Todo\\n- [x] Done'; "
         "section = StatusNote(body, CHANGES).first_task_section(); "
         "assert body[section.body_start:section.body_end] == '\\n- [x] Done'"],
        cwd=SCRIPTS, check=True, timeout=15,
    )


@pytest.mark.parametrize("fence", ["```markdown", "~~~~ markdown"])
def test_todo_examples_inside_code_fences_do_not_count(tmp_path, monkeypatch, fence):
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    target = note(tmp_path, "note.md")
    target.write_text(
        f"---\nstatus: open\n---\n## 할 일\n\n## 처리 결과\n\n- Recorded result\n\n{fence}\n"
        f"## 할 일\n- [x] Example\n{fence[0] * 5}\n",
        encoding="utf-8",
    )
    info = scan.classify(target, AREAS)
    assert info["todo_done"] == 0
    assert scan.bucket(info) == "review"
    assert "Example" not in info["todo_excerpt"]


@pytest.mark.parametrize("fence_example", ["<!--\n```\n-->\n", "Text\x85```\n"])
def test_todo_in_real_section_after_literal_fence_marker(tmp_path, monkeypatch, fence_example):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    target = note(tmp_path, "note.md")
    original = (
        "---\nstatus: open\n---\n## 할 일\n- [x] Done\n"
        f"## 처리 결과\nRecorded\n{fence_example}## 할일\n- [ ] Follow up\n"
    ).encode("utf-8")
    target.write_bytes(original)
    assert scan.bucket(scan.classify(target, AREAS)) == "keep_open"
    assert apply.cmd_close(["10_Areas/note.md"]) == 1
    assert target.read_bytes() == original


def test_empty_level_two_heading_ends_todo_section(tmp_path, monkeypatch):
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    target = note(tmp_path, "note.md")
    target.write_text(
        "---\nstatus: open\n---\n## 할 일\n\n##\n- [x] Reference\n## 처리 결과\nRecorded\n",
        encoding="utf-8",
    )
    info = scan.classify(target, AREAS)
    assert info["todo_done"] == 0
    assert scan.bucket(info) == "review"


@pytest.mark.parametrize(
    ("folder", "heading", "quote", "newline"),
    [
        ("10_Areas", "할 일", "", "\n"),
        ("10_Areas", "할일", "> ", "\r\n"),
        ("14_Changes", "✅ Todo", "> ", "\r"),
    ],
)
def test_close_rechecks_todos_after_scan(tmp_path, monkeypatch, capsys, folder, heading, quote, newline):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    body = (
        f"---\nstatus: open\n---\n## {heading}\n\n{quote}- [x] Complete\n\n"
        "## 처리 결과\n\n- Recorded result\n\n## Other\n- [ ] Outside todo section\n"
    )

    late = tmp_path / folder / "late.md"
    profile = profile_for_path(late, tmp_path)
    done = late.with_name("done.md")
    late.parent.mkdir()
    for target in (late, done):
        target.write_bytes(body.replace("\n", newline).encode("utf-8"))
        assert scan.bucket(scan.classify(target, profile)) == "auto_close"
    changed = body.replace("Complete\n", f"Complete\n{quote}- [ ] Added after scan\n")
    if heading == "할일":
        changed = body.replace("## 처리 결과", "## 할 일\n\n- [ ] Added after scan\n\n## 처리 결과")
    original = changed.replace("\n", newline).encode("utf-8")
    late.write_bytes(original)
    info = scan.classify(late, profile)
    assert scan.bucket(info) == "keep_open"
    assert "Added after scan" in info["todo_excerpt"]
    report = tmp_path / "close.jsonl"

    assert apply.main(["apply.py", "close", f"{folder}/late.md", f"{folder}/done.md",
                       "--report", str(report)]) == 1
    assert f"ERR close {folder}/late.md  — unchecked todo remains" in capsys.readouterr().out
    assert late.read_bytes() == original
    assert b"status: closed" in done.read_bytes()
    assert [row["event"] for row in records(report)] == ["planned", "failed", "closed"]


def test_report_retains_successes_when_other_targets_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    first = note(tmp_path, "first.md")
    already = note(tmp_path, "already.md", "closed")
    report = tmp_path / "reports" / "close.jsonl"
    assert apply.cmd_close([
        "10_Areas/first.md", "10_Areas/already.md", "10_Areas/missing.md",
        "--report", str(report),
    ]) == 1
    rows = records(report)
    assert [r["event"] for r in rows] == ["planned", "closed", "failed", "failed"]
    assert rows[1]["path"] == "10_Areas/first.md"
    assert rows[1]["recorded_at"][:10]
    assert "status: closed" in first.read_text()
    assert "2026-01-01" in already.read_text()
    assert not (tmp_path / "_Wiki").exists()


def test_existing_report_prevents_mutation(tmp_path, monkeypatch):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    target = note(tmp_path, "first.md")
    report = tmp_path / "close.jsonl"
    report.write_text("prior recovery evidence\n")
    assert apply.cmd_close(["10_Areas/first.md", "--report", str(report)]) == 1
    assert "status: open" in target.read_text()
    assert report.read_text() == "prior recovery evidence\n"


def test_report_failure_stops_before_closing_notes(tmp_path, monkeypatch):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    target = note(tmp_path, "first.md")
    def fail(*args):
        raise OSError("disk unavailable")
    monkeypatch.setattr(apply, "_record", fail)
    assert apply.cmd_close(["10_Areas/first.md", "--report", str(tmp_path / "close.jsonl")]) == 1
    assert "status: open" in target.read_text()


def test_interrupted_result_write_retains_plan_and_stops_next_note(tmp_path, monkeypatch):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    first = note(tmp_path, "first.md")
    second = note(tmp_path, "second.md")
    report = tmp_path / "close.jsonl"
    original = apply._record
    def fail_after_plan(stream, entry):
        if entry["event"] != "planned":
            raise OSError("disk unavailable")
        original(stream, entry)
    monkeypatch.setattr(apply, "_record", fail_after_plan)
    assert apply.cmd_close([
        "10_Areas/first.md", "10_Areas/second.md", "--report", str(report),
    ]) == 1
    assert records(report)[0]["paths"] == ["10_Areas/first.md", "10_Areas/second.md"]
    assert "status: closed" in first.read_text()
    assert "status: open" in second.read_text()


def test_legacy_close_output_is_preserved(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    note(tmp_path, "first.md")
    assert apply.cmd_close(["10_Areas/first.md"]) == 0
    assert capsys.readouterr().out == "OK  close 10_Areas/first.md  — ok\n"
