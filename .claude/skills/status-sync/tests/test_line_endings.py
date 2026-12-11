"""Check that status-sync edits preserve the note's original bytes."""
from __future__ import annotations

import importlib.util
import json
import sys
from codecs import BOM_UTF8
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import scan

SPEC = importlib.util.spec_from_file_location(
    "status_apply_line_endings", SCRIPTS / "apply.py"
)
apply = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(apply)

NOTE = (
    "---\nstatus: open\ndate modified: 2026-01-01\n---\n"
    "# Work\n\n## 할 일\n\n> [!todo]+ 할 일\n> - [ ] 기존\n\n"
    "## 처리 결과\n\n- 결과"
)
NOW = datetime(2026, 9, 12, 13, 14, 15)


@pytest.fixture(params=["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def newline(request):
    return request.param


@pytest.fixture(params=[b"", BOM_UTF8], ids=["no-bom", "bom"])
def bom(request):
    return request.param


def test_scan_and_close_preserve_note_bytes(tmp_path, monkeypatch, capsys, newline, bom):
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    monkeypatch.setattr(scan, "BUNDLE_PATH", tmp_path / "review.jsonl")
    monkeypatch.setattr(sys, "argv", ["scan.py"])
    path = tmp_path / "10_Areas" / "note.md"
    path.parent.mkdir()
    original = NOTE.replace("- [ ] 기존", "- [x] 기존")
    original_bytes = bom + original.replace("\n", newline).encode("utf-8")
    path.write_bytes(original_bytes)

    assert scan.main() == 0
    assert json.loads(capsys.readouterr().out)["auto_close"] == [
        {"path": str(path.relative_to(tmp_path))}
    ]
    assert path.read_bytes() == original_bytes

    with patch.object(apply, "datetime") as clock:
        clock.now.return_value = NOW
        assert apply.close_note(path) == (True, "ok")

    expected = original.replace("status: open", "status: closed").replace(
        "date modified: 2026-01-01", "date modified: 2026-09-12 13:14:15"
    )
    assert path.read_bytes() == bom + expected.replace("\n", newline).encode("utf-8")

    assert scan.main() == 0
    assert json.loads(capsys.readouterr().out)["auto_close"] == []


def test_add_todo_preserves_note_bytes(tmp_path, newline, bom):
    path = tmp_path / "note.md"
    path.write_bytes(bom + NOTE.replace("\n", newline).encode("utf-8"))
    with patch.object(apply, "datetime") as clock:
        clock.now.return_value = NOW
        assert apply.add_todo(path, "신규") == (True, "ok")

    expected = NOTE.replace("> - [ ] 기존\n", "> - [ ] 기존\n> - [ ] 신규 ➕ 2026-09-12\n")
    assert path.read_bytes() == bom + expected.replace("\n", newline).encode("utf-8")


def test_empty_frontmatter_does_not_read_status_from_body(tmp_path, monkeypatch, newline, bom):
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    path = tmp_path / "note.md"
    text = "---\n---\nstatus: open\n---\n## 할 일\n- [x] 완료\n\n## 처리 결과\n- 결과\n"
    original = bom + text.replace("\n", newline).encode("utf-8")
    path.write_bytes(original)

    assert scan.classify(path, scan.PROFILES[0]) is None
    assert apply.close_note(path) == (False, "status is not 'open'")
    assert path.read_bytes() == original


def test_bom_note_with_result_template_comment_requires_review(tmp_path, monkeypatch):
    monkeypatch.setattr(scan, "VAULT", tmp_path)
    path = tmp_path / "note.md"
    text = NOTE.replace("- [ ] 기존", "- [x] 기존").replace("- 결과", "<!-- Enter the result here -->")
    path.write_bytes(BOM_UTF8 + text.encode("utf-8"))

    assert scan.bucket(scan.classify(path, scan.PROFILES[0])) == "review"


def test_mixed_line_endings_preserve_surrounding_text(tmp_path):
    path = tmp_path / "note.md"
    original = (
        "---\r\nstatus: open\n\r\n---\r\n# Work\n\n## 🏷 Todo\r\n"
        "\n- [x] Existing\r\n\r\n## Result\n- Done\n"
    ).encode("utf-8")
    path.write_bytes(original)

    with patch.object(apply, "datetime") as clock:
        clock.now.return_value = NOW
        assert apply.close_note(path) == (True, "ok")
        assert apply.add_todo(path, "New") == (True, "ok")

    expected = original.replace(b"status: open", b"status: closed").replace(
        b"- [x] Existing\r\n", "- [x] Existing\r\n- [ ] New ➕ 2026-09-12\r\n".encode("utf-8")
    )
    assert path.read_bytes() == expected


@pytest.mark.parametrize("heading", ["Todo", "✅ Todo"])
def test_add_todo_uses_changes_profile(tmp_path, monkeypatch, heading, newline, bom):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    path = tmp_path / "14_Changes" / "note.md"
    path.parent.mkdir()
    original = NOTE.replace("## 할 일", f"## {heading}")
    path.write_bytes(bom + original.replace("\n", newline).encode("utf-8"))

    with patch.object(apply, "datetime") as clock:
        clock.now.return_value = NOW
        assert apply.add_todo(path, "신규") == (True, "ok")

    expected = original.replace("> - [ ] 기존\n", "> - [ ] 기존\n> - [ ] 신규 ➕ 2026-09-12\n")
    assert path.read_bytes() == bom + expected.replace("\n", newline).encode("utf-8")


@pytest.mark.parametrize("heading", ["할 일", "할일"])
def test_add_todo_uses_areas_profile(tmp_path, monkeypatch, heading):
    monkeypatch.setattr(apply, "VAULT", tmp_path)
    path = tmp_path / "10_Areas" / "note.md"
    path.parent.mkdir()
    todo_section = NOTE[NOTE.index("## 할 일"):].replace("## 할 일", f"## {heading}")
    original = "## 🏷 Todo\n\n- [x] Other list\n\n" + todo_section
    path.write_bytes(original.encode("utf-8"))

    with patch.object(apply, "datetime") as clock:
        clock.now.return_value = NOW
        assert apply.add_todo(path, "신규") == (True, "ok")

    expected = original.replace("> - [ ] 기존\n", "> - [ ] 기존\n> - [ ] 신규 ➕ 2026-09-12\n")
    assert path.read_bytes() == expected.encode("utf-8")
