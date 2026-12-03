"""Path classification is independent of the caller's path representation."""

import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vault_path import VaultPath, filesystem_path, normalize_path


@pytest.mark.parametrize(("raw", "windows", "expected"), [
    ("/vault/10_Areas/학사/노트.md", False, "/vault/10_Areas/학사/노트.md"),
    ("10_Areas/학사/노트.md", False, "10_Areas/학사/노트.md"),
    ("/c/vault/10_Areas/학사/노트.md", True, "C:/vault/10_Areas/학사/노트.md"),
    (unicodedata.normalize("NFD", "10_Areas/학사/노트.md"), False, "10_Areas/학사/노트.md"),
    (r"C:\vault\10_Areas\학사\노트.md", True, "C:/vault/10_Areas/학사/노트.md"),
    (r"10_Areas\학사\노트.md", False, "10_Areas/학사/노트.md"),
])
def test_normalization_and_area_classification(raw, windows, expected):
    normalized = normalize_path(raw, windows=windows)
    assert normalized == expected
    path = VaultPath(normalized)
    assert path.is_markdown and path.is_area_body
    assert path.parts_after("10_Areas") == ("학사", "노트.md")


def test_area_wrapper_body_and_child():
    assert VaultPath("10_Areas/학사/요청/_요청.md").is_area_body
    assert not VaultPath("10_Areas/학사/요청/원문.md").is_area_body


def test_native_path_preserves_unicode_spelling():
    filename = unicodedata.normalize("NFD", "노트.md")
    assert filesystem_path(filename).name == filename
