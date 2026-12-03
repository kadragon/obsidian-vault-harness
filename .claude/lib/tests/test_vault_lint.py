#!/usr/bin/env python3
"""Regression tests for read-only lint baseline comparisons."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unicodedata
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "vault_lint.py"


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "vault"
        self.root.mkdir()
        self.note = self.root / "일반.md"
        self.note.write_text("[[없는 문서]]\n", encoding="utf-8")
        self.baseline = Path(self.tmp.name) / "baseline.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, check="deadlink", fmt="json"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--vault", str(self.root),
             *(["--check", check] if check else []), "--format", fmt, *args],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.tmp.name)})

    def snapshot(self, **kwargs):
        r = self.run_cli(**kwargs)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.baseline.write_text(r.stdout, encoding="utf-8")
        return json.loads(r.stdout)

    def compare(self, *args, **kwargs):
        return self.run_cli("--baseline", str(self.baseline), "--strict", *args, **kwargs)

    def test_syncthing_versions_and_trash_are_not_scanned(self):
        # Old versions under .stversions/ once made up 96% of findings (2026-11-12).
        for d in (".stversions/sub", ".trash"):
            (self.root / d).mkdir(parents=True)
            (self.root / d / "옛사본~20260825-110257.md").write_text("[[없는 문서2]]\n", encoding="utf-8")
        report = json.loads(self.run_cli().stdout)
        self.assertEqual(report["notes"], 1)
        self.assertEqual([f["path"] for f in report["findings"]], ["일반.md"])

    def test_existing_findings_and_line_shifts_pass(self):
        self.snapshot()
        self.note.write_text("\n\n[[없는 문서]]\n", encoding="utf-8")
        r = self.compare()
        self.assertEqual(r.returncode, 0, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["baseline"]["existing"], 1)

    def test_powershell_redirect_encodings_accepted(self):
        # PowerShell 5.1 `>` writes UTF-16 LE with BOM; `Out-File -Encoding utf8` writes a UTF-8 BOM.
        text = json.dumps(self.snapshot(), ensure_ascii=False)
        for encoding in ("utf-8-sig", "utf-16"):
            with self.subTest(encoding=encoding):
                self.baseline.write_text(text, encoding=encoding)
                r = self.compare()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(r.stdout)["baseline"]["existing"], 1)

    def test_output_flag_writes_utf8_report_without_shell_redirect(self):
        # A PowerShell 5.1 `>` re-decodes stdout with the console code page and garbles Hangul.
        r = self.run_cli("--output", str(self.baseline))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertIn("없는 문서", self.baseline.read_text(encoding="utf-8"))
        r = self.compare()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["baseline"]["existing"], 1)

    def test_new_and_duplicate_findings_fail(self):
        self.snapshot()
        self.note.write_text("[[없는 문서]]\n[[없는 문서]]\n[[새 문서]]\n", encoding="utf-8")
        r = self.compare()
        self.assertEqual(r.returncode, 1, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(len(report["findings"]), 2)
        self.assertEqual(report["baseline"]["existing"], 1)

    def test_resolved_findings_and_text_formats(self):
        self.snapshot()
        self.note.write_text("", encoding="utf-8")
        for fmt in ("json", "text", "markdown"):
            with self.subTest(fmt=fmt):
                r = self.compare(fmt=fmt)
                self.assertEqual(r.returncode, 0, r.stderr)
                if fmt == "json":
                    self.assertEqual(json.loads(r.stdout)["baseline"]["resolved"], 1)
                else:
                    self.assertIn("baseline", r.stdout)

    def test_changed_path_or_detail_is_new(self):
        self.snapshot()
        self.note.rename(self.root / "다른.md")
        r = self.compare()
        self.assertEqual(r.returncode, 1)
        (self.root / "다른.md").rename(self.note)
        self.note.write_text("[[다른 대상]]\n", encoding="utf-8")
        self.assertEqual(self.compare().returncode, 1)

    def test_missing_corrupt_and_invalid_baselines_fail_closed(self):
        self.assertEqual(self.compare().returncode, 2)
        for content in ("{", "[]", "{}"):
            with self.subTest(content=content):
                self.baseline.write_text(content, encoding="utf-8")
                r = self.compare()
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_incompatible_checks_and_malformed_findings_rejected(self):
        report = self.snapshot()
        self.assertEqual(self.compare(check="orphan").returncode, 2)
        for field, value in (("path", None), ("line", "2"), ("check", "orphan")):
            with self.subTest(field=field):
                bad = json.loads(json.dumps(report))
                bad["findings"][0][field] = value
                self.baseline.write_text(json.dumps(bad), encoding="utf-8")
                self.assertEqual(self.compare().returncode, 2)

    def test_comparison_report_cannot_be_reused_as_full_baseline(self):
        self.snapshot()
        r = self.compare()
        self.baseline.write_text(r.stdout, encoding="utf-8")
        self.assertEqual(self.compare().returncode, 2)

    def test_without_baseline_strict_still_fails(self):
        self.assertEqual(self.run_cli("--strict").returncode, 1)

    def test_default_shared_rules_and_baseline(self):
        def write(rel, text=""):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

        write("12_Projects/loose.md", "#업무/known\n#업무/unknown\n- [ ] 작업 📅 TBD\n")
        write("12_Projects/README.md")
        write("10_Areas/known/bare/_bare.md")
        write("10_Areas/known/deep/extra/note.md")
        write("10_Areas/known/attached/_attached.md")
        write("10_Areas/known/attached/sub/document.PDF")
        write("10_Areas/known/multi/first.md")
        write("10_Areas/known/multi/second.md")
        write("14_Changes/incident/bad.md")
        write("90_Archive/12_Projects/old.md", "#업무/unknown\n- [ ] 작업\n")
        write(".trash/10_Areas/old/bare/_bare.md", "#업무/unknown\n- [ ] 작업\n")
        write("20_Training/course.md", "- [ ] 작업\n")
        write("_Wiki/topics/reference.md", "#업무/unknown\n")
        write("_Sources/reference.md", "- [ ] 작업\n")

        report = self.snapshot(check=None)
        tags = {f["path"]: f for f in report["findings"] if f["check"] == "tag"}
        dates = {f["path"]: f for f in report["findings"] if f["check"] == "due-date"}
        self.assertEqual(set(tags), {"12_Projects/loose.md", "_Wiki/topics/reference.md"})
        self.assertEqual(set(dates), {"12_Projects/loose.md", "_Sources/reference.md"})
        self.assertEqual(report["counts"]["tag"], 2)
        self.assertEqual(report["counts"]["due-date"], 2)
        tag = tags["12_Projects/loose.md"]
        due = dates["12_Projects/loose.md"]
        self.assertIn("unknown area 'unknown'", tag["detail"])
        self.assertEqual(due["line"], 3)
        self.assertIn("📅 값 'TBD'", due["detail"])
        self.assertCountEqual(
            [f["path"] for f in report["findings"] if f["check"] == "folder"],
            ["12_Projects/loose.md", "12_Projects/README.md", "10_Areas/known/bare/_bare.md",
             "10_Areas/known/deep/extra/note.md", "14_Changes/incident/bad.md"],
        )
        r = self.compare(check=None)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["findings"], [])
        write("12_Projects/loose.md", "#업무/other\n")
        r = self.compare(check=None)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["counts"], {"tag": 1})

    def test_unicode_paths_keep_their_filesystem_spelling_for_reads(self):
        relative = "10_Areas/업무/요청/_요청.md"
        note = self.root / unicodedata.normalize("NFD", relative)
        note.parent.mkdir(parents=True)
        note.write_text("#업무/unknown\n- [ ] 작업\n", encoding="utf-8")

        r = self.run_cli(check="folder")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([f["path"] for f in json.loads(r.stdout)["findings"]], [relative])
        (note.parent / "attachment.pdf").touch()

        r = self.run_cli("--check", "due-date", "--check", "folder", check="tag")
        self.assertEqual(r.returncode, 0, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["counts"], {"tag": 1, "due-date": 1})
        self.assertEqual({f["path"] for f in report["findings"]}, {relative})

    def test_distinct_files_with_same_nfc_name_are_both_checked(self):
        name = "메모.md"
        nfc = self.root / name
        nfd = self.root / unicodedata.normalize("NFD", name)
        nfc.write_text("- [ ] 첫 번째 할 일\n", encoding="utf-8")
        if nfd.exists():
            self.skipTest("filesystem treats the normalized names as aliases")
        nfd.write_text("- [ ] 두 번째 할 일\n", encoding="utf-8")

        r = self.run_cli(check="due-date")
        self.assertEqual(r.returncode, 0, r.stderr)
        findings = json.loads(r.stdout)["findings"]
        self.assertEqual([f["path"] for f in findings], [name, name])
        self.assertTrue(any("첫 번째 할 일" in f["detail"] for f in findings))
        self.assertTrue(any("두 번째 할 일" in f["detail"] for f in findings))

    def test_rules_digest_and_counts_mismatch_rejected(self):
        report = self.snapshot()
        for field, value in (("rules_digest", "old-rules"), ("counts", {})):
            with self.subTest(field=field):
                bad = dict(report, **{field: value})
                self.baseline.write_text(json.dumps(bad), encoding="utf-8")
                self.assertEqual(self.compare().returncode, 2)

    def test_unicode_normalization_and_non_strict_reporting(self):
        report = self.snapshot()
        report["findings"][0]["path"] = unicodedata.normalize("NFD", self.note.name)
        self.baseline.write_text(json.dumps(report), encoding="utf-8")
        self.assertEqual(self.compare().returncode, 0)
        self.note.write_text("[[새 문서]]", encoding="utf-8")
        r = self.run_cli("--baseline", str(self.baseline))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(json.loads(r.stdout)["findings"]), 1)


if __name__ == "__main__":
    unittest.main()
