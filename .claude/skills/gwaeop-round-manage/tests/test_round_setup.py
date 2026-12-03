#!/usr/bin/env python3
"""Regression tests for round_setup.py — generate/verify without Hancom COM.

Run directly: ``python3 .claude/skills/gwaeop-round-manage/tests/test_round_setup.py`` must exit 0.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
SCRIPT = HERE.parent.parent / "scripts" / "round_setup.py"
spec = importlib.util.spec_from_file_location("round_setup", SCRIPT)
assert spec and spec.loader
rs = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = rs
spec.loader.exec_module(rs)

MEMBERS5 = [
    {"name": "홍길동", "org": "전산센터", "position": "전산센터장"},
    {"name": "박문수", "org": "가상학과", "position": "교수"},
    {"name": "이몽룡", "org": "가상교육청", "position": "과장", "consent": True},
    {"name": "임꺽정", "org": "다라대학교", "position": "과장"},
    {"name": "성춘향", "org": "가상부처", "position": "", "consent": True},
]
PROJECTS = [
    {"id": "2026-035", "title": "샘플 플랫폼 구축 용역", "dept": "가상연구소", "period": True},
    {"id": "2026-036", "title": "샘플 <교과> 콘텐츠 개발 & 보급", "dept": "가상협력단", "period": False},
]


def write_round(d: Path, members=MEMBERS5, projects=PROJECTS, start="2026-10-08", end="2026-10-12", chair="홍길동") -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "_round.json").write_text(json.dumps({
        "round": 10, "institution": "가나대학교", "review_start": start, "review_end": end, "chair": chair,
        "members": members, "projects": projects}, ensure_ascii=False), encoding="utf-8")
    return d


def exact_exists(p: Path) -> bool:
    # Linux/NTFS treat NFC and NFD spellings as different names; APFS folds them.
    return p.parent.is_dir() and p.name in {f.name for f in p.parent.iterdir()}


def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        rc = fn(*a)
    return rc, buf.getvalue()


class FormatTests(unittest.TestCase):
    def test_krange(self):
        d = dt.date
        self.assertEqual(rs.krange(d(2026, 6, 19), d(2026, 6, 22)), "2026년 6월 19일~22일")
        self.assertEqual(rs.krange(d(2026, 7, 7), d(2026, 7, 7)), "2026년 7월 7일")
        self.assertEqual(rs.krange(d(2026, 10, 30), d(2026, 11, 2)), "2026년 10월 30일~11월 2일")
        self.assertEqual(rs.krange(d(2026, 12, 30), d(2027, 1, 4)), "2026년 12월 30일~2027년 1월 4일")

    def test_spaced(self):
        self.assertEqual(rs.spaced("홍길동"), "홍 길 동")


class SignatureGridTests(unittest.TestCase):
    def test_one_member_matches_9th_round(self):
        self.assertEqual(rs.signature_grid(1)[:2], ["member", "chair"])

    def test_four_members_chair_bottom_right(self):
        self.assertEqual(rs.signature_grid(4), ["member"] * 4 + ["empty", "chair"])

    def test_every_size_has_k_members_and_one_chair_in_right_column(self):
        for k in range(1, 6):
            g = rs.signature_grid(k)
            self.assertEqual(g.count("member"), k)
            self.assertEqual(g.count("chair"), 1)
            self.assertEqual(g.index("chair") % 2, 1, k)


class PlanTests(unittest.TestCase):
    def test_counts_and_numbering(self):
        with tempfile.TemporaryDirectory() as td:
            r = rs.load_round(write_round(Path(td) / "r"))
            names = [d.filename for d in rs.plan(r)]
            # period: 5인 × 3 + 종합 2 = 17 / non-period: 5인 × 2 + 종합 1 = 11
            self.assertEqual(len(names), 28)
            self.assertIn("2026-035_4_과업내용 확정 종합 심의 결과서.hwpx", names)
            self.assertIn("2026-035_5_소프트웨어 개발사업의 적정 사업기간 종합 산정서.hwpx", names)
            self.assertIn("2026-036_3_과업내용 확정 종합 심의 결과서.hwpx", names)
            self.assertIn("2026-036_1_서약서_성춘향.hwpx", names)

    def test_config_errors_exit(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(SystemExit):
                rs.load_round(write_round(Path(td) / "a", chair="없는사람"))
            with self.assertRaises(SystemExit):
                rs.load_round(write_round(Path(td) / "b", start="2026-10-12", end="2026-10-08"))
            with self.assertRaises(SystemExit):
                rs.load_round(write_round(Path(td) / "c", members=MEMBERS5[:1]))

    def test_non_boolean_flags_exit(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(SystemExit):
                rs.load_round(write_round(Path(td) / "a", projects=[dict(PROJECTS[0], period="false")]))
            with self.assertRaises(SystemExit):
                rs.load_round(write_round(Path(td) / "b", members=[dict(MEMBERS5[0], consent="false"), *MEMBERS5[1:]]))


class GenerateVerifyTests(unittest.TestCase):
    def run_round(self, members):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        rd = write_round(Path(td.name) / "202610_제10차과업심의", members=members)
        rc, out = quiet(rs.main, ["generate", str(rd), "--no-validate"])
        self.assertEqual(rc, 0, out)
        return rd

    def test_five_member_round_verifies_clean(self):
        rd = self.run_round(MEMBERS5)
        rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 0, out)

    def test_two_member_round_verifies_clean(self):
        rd = self.run_round(MEMBERS5[:2])
        rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 0, out)

    def test_xml_special_chars_escaped(self):
        rd = self.run_round(MEMBERS5)
        f = rd / "2026-036" / "2026-036_3_과업내용 확정 종합 심의 결과서.hwpx"
        xml = zipfile.ZipFile(f).read("Contents/section0.xml").decode()
        self.assertIn("샘플 &lt;교과&gt; 콘텐츠 개발 &amp; 보급", xml)

    def test_summary_has_all_member_signature_slots(self):
        rd = self.run_round(MEMBERS5)
        texts = [t.strip() for t in rs.doc_texts(rd / "2026-035" / "2026-035_4_과업내용 확정 종합 심의 결과서.hwpx")]
        self.assertEqual(texts.count("위       원"), 4)
        self.assertEqual(texts.count("위   원   장"), 1)
        texts = [t.strip() for t in rs.doc_texts(rd / "2026-035" / "2026-035_5_소프트웨어 개발사업의 적정 사업기간 종합 산정서.hwpx")]
        self.assertEqual(sum(t.startswith("위원 ") and t.endswith("(서명)") for t in texts), 4)

    def test_existing_files_refused_without_force(self):
        rd = self.run_round(MEMBERS5)
        with self.assertRaises(SystemExit):
            quiet(rs.main, ["generate", str(rd), "--no-validate"])
        rc, _ = quiet(rs.main, ["generate", str(rd), "--no-validate", "--force"])
        self.assertEqual(rc, 0)

    def test_verify_catches_wrong_value_missing_and_extra(self):
        rd = self.run_round(MEMBERS5)
        f = rd / "2026-035" / "2026-035_1_서약서_이몽룡.hwpx"
        with zipfile.ZipFile(f) as z:
            entries = [(i, z.read(i)) for i in z.infolist()]
        with zipfile.ZipFile(f, "w") as z:
            for i, data in entries:
                if i.filename == "Contents/section0.xml":
                    data = data.decode().replace("가상교육청", "다른기관").encode()
                z.writestr(i, data, compress_type=i.compress_type)
        (rd / "2026-035" / "2026-035_2_과업내용 확정 위원별 심의 결과서_임꺽정.hwpx").unlink()
        (rd / "2026-035" / "2026-035_1_서약서_장길산.hwpx").write_bytes(b"")
        rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL 2026-035/2026-035_1_서약서_이몽룡.hwpx: 소속 가상교육청", out)
        self.assertIn("MISSING 2026-035/2026-035_2_과업내용 확정 위원별 심의 결과서_임꺽정.hwpx", out)
        self.assertIn("EXTRA 2026-035/2026-035_1_서약서_장길산.hwpx", out)

    def test_verify_matches_nfd_filenames(self):
        # macOS (and Syncthing from it) hands back Hangul names decomposed.
        rd = self.run_round(MEMBERS5)
        f = rd / "2026-035" / "2026-035_1_서약서_이몽룡.hwpx"
        data = f.read_bytes()
        f.unlink()
        (f.parent / unicodedata.normalize("NFD", f.name)).write_bytes(data)
        rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 0, out)

    def test_verify_reports_nfc_nfd_twin_as_extra(self):
        rd = self.run_round(MEMBERS5)
        f = rd / "2026-035" / "2026-035_1_서약서_이몽룡.hwpx"
        twin = f.parent / unicodedata.normalize("NFD", f.name)
        # APFS folds the two spellings into one file; simulate a Linux/NTFS listing instead.
        real_iterdir = Path.iterdir
        def iterdir(p):
            items = list(real_iterdir(p))
            return iter(items + [twin] if p.name == f.parent.name else items)
        with mock.patch.object(Path, "iterdir", iterdir), mock.patch.object(rs, "doc_texts", return_value=[]), \
                mock.patch.object(rs, "check_doc", return_value=[]):
            rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 1, out)
        self.assertIn("EXTRA 2026-035/2026-035_1_서약서_이몽룡.hwpx", out)

    def test_generate_sees_nfd_existing(self):
        rd = self.run_round(MEMBERS5)
        for g in rd.glob("*/*.hwpx"):
            g.rename(g.parent / unicodedata.normalize("NFD", g.name))
        f = rd / "2026-035" / "2026-035_1_서약서_이몽룡.hwpx"
        nfd = f.parent / unicodedata.normalize("NFD", f.name)
        with mock.patch.object(Path, "exists", exact_exists), self.assertRaises(SystemExit):
            quiet(rs.main, ["generate", str(rd), "--no-validate"])
        with mock.patch.object(Path, "exists", exact_exists):
            rc, _ = quiet(rs.main, ["generate", str(rd), "--no-validate", "--force"])
        self.assertEqual(rc, 0)
        self.assertEqual([p.name for p in f.parent.iterdir() if rs.nfc(p.name) == f.name], [nfd.name])

    def test_blank_position_renders_empty(self):
        rd = self.run_round(MEMBERS5)
        xml = zipfile.ZipFile(rd / "2026-035" / "2026-035_1_서약서_성춘향.hwpx").read("Contents/section0.xml").decode()
        self.assertNotIn("<hp:t></hp:t>", xml)
        self.assertNotIn("{{", xml)

    def test_institution_comes_from_config(self):
        rd = self.run_round(MEMBERS5)
        xml = zipfile.ZipFile(rd / "2026-035" / "2026-035_1_서약서_성춘향.hwpx").read("Contents/section0.xml").decode()
        self.assertEqual(xml.count("가나대학교"), 3)

    def test_same_day_round_checks_bottom_date_separately(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        rd = write_round(Path(td.name) / "r", start="2026-10-08", end="2026-10-08")
        self.assertEqual(quiet(rs.main, ["generate", str(rd), "--no-validate"])[0], 0)
        self.assertEqual(quiet(rs.main, ["verify", str(rd)])[0], 0)
        f = rd / "2026-036" / "2026-036_3_과업내용 확정 종합 심의 결과서.hwpx"
        with zipfile.ZipFile(f) as z:
            entries = [(i, z.read(i)) for i in z.infolist()]
        with zipfile.ZipFile(f, "w") as z:
            for i, data in entries:
                if i.filename == "Contents/section0.xml":
                    s = data.decode()
                    at = s.rfind("2026년 10월 8일")
                    data = (s[:at] + "2026년 10월 9일" + s[at + len("2026년 10월 8일"):]).encode()
                z.writestr(i, data, compress_type=i.compress_type)
        rc, out = quiet(rs.main, ["verify", str(rd)])
        self.assertEqual(rc, 1, out)
        self.assertIn("하단 날짜", out)

    def test_review_opinion_marker_at_end_is_failure_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            r = rs.load_round(write_round(Path(td) / "r"))
            d = next(d for d in rs.plan(r) if d.kind == rs.DOC_SUMMARY_RESULT)
            self.assertIn("검토의견 공란", rs.check_doc(r, d, ["[검토의견]"]))

    def test_invalid_output_is_not_published(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        rd = write_round(Path(td.name) / "r", members=MEMBERS5[:2])
        bad = subprocess.CompletedProcess([], 1, "bad", "")
        with mock.patch.object(rs, "find_hwpx_scripts", return_value=Path(td.name)), \
                mock.patch.object(rs, "run_py", return_value=bad):
            rc, _ = quiet(rs.main, ["generate", str(rd)])
        self.assertEqual(rc, 1)
        self.assertEqual(list(rd.rglob("*.hwpx")), [])

    def test_failed_validation_preserves_existing_output(self):
        rd = self.run_round(MEMBERS5[:2])
        originals = {path: path.read_bytes() for path in rd.rglob("*.hwpx")}
        self.assertTrue(originals)
        bad = subprocess.CompletedProcess([], 1, "bad", "")
        with mock.patch.object(rs, "find_hwpx_scripts", return_value=rd), \
                mock.patch.object(rs, "run_py", return_value=bad):
            rc, _ = quiet(rs.main, ["generate", str(rd), "--force"])
        self.assertEqual(rc, 1)
        self.assertEqual({path: path.read_bytes() for path in rd.rglob("*.hwpx")}, originals)

    def test_mimetype_first_and_stored(self):
        rd = self.run_round(MEMBERS5[:2])
        with zipfile.ZipFile(rd / "2026-036" / "2026-036_1_서약서_홍길동.hwpx") as z:
            first = z.infolist()[0]
        self.assertEqual(first.filename, "mimetype")
        self.assertEqual(first.compress_type, zipfile.ZIP_STORED)


class BundleArgTests(unittest.TestCase):
    def test_repeated_valid_member_is_not_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            rd = write_round(Path(td) / "r")
            with self.assertRaises(SystemExit) as cm:
                quiet(rs.main, ["bundle", str(rd), "--member", "이몽룡", "--member", "이몽룡"])
            self.assertNotIn("members에 없는 이름", str(cm.exception))
            with self.assertRaises(SystemExit) as cm:
                quiet(rs.main, ["bundle", str(rd), "--member", "없는사람"])
            self.assertIn("없는사람", str(cm.exception))

    def test_src_reads_parts_from_generate_out(self):
        with tempfile.TemporaryDirectory() as td:
            rd = write_round(Path(td) / "r", members=MEMBERS5[:2])
            src = Path(td) / "gen"
            self.assertEqual(quiet(rs.main, ["generate", str(rd), "--out", str(src), "--no-validate"])[0], 0)
            with self.assertRaises(SystemExit) as cm:
                quiet(rs.main, ["bundle", str(rd), "--member", "홍길동"])
            self.assertIn(str(rd), str(cm.exception))
            ok = subprocess.CompletedProcess([], 0, "", "")
            with mock.patch.object(rs, "run_py", return_value=ok) as run:
                rc, _ = quiet(rs.main, ["bundle", str(rd), "--src", str(src), "--member", "홍길동"])
            self.assertEqual(rc, 0)
            _, _, out, _, n, *parts = run.call_args.args  # MERGE -o out --expect-pages n *parts
            self.assertEqual(n, len(parts))
            # macOS tempdirs live under the /var -> /private/var symlink; compare resolved.
            self.assertEqual(Path(out).parent.resolve(), rd.resolve())
            self.assertTrue(parts and all(src in Path(p).parents for p in parts), parts)

    def test_bundle_finds_nfd_parts(self):
        with tempfile.TemporaryDirectory() as td:
            rd = write_round(Path(td) / "r", members=MEMBERS5[:2])
            self.assertEqual(quiet(rs.main, ["generate", str(rd), "--no-validate"])[0], 0)
            for f in rd.glob("*/*.hwpx"):
                f.rename(f.parent / unicodedata.normalize("NFD", f.name))
            ok = subprocess.CompletedProcess([], 0, "", "")
            with mock.patch.object(Path, "exists", exact_exists), mock.patch.object(rs, "run_py", return_value=ok) as run:
                rc, _ = quiet(rs.main, ["bundle", str(rd), "--member", "홍길동"])
            self.assertEqual(rc, 0)
            parts = run.call_args.args[5:]
            self.assertTrue(parts and all(Path(p).exists() for p in parts), parts)


class HwpxScriptsTests(unittest.TestCase):
    def test_partial_claude_install_does_not_hide_legacy_validator(self):
        with tempfile.TemporaryDirectory() as td:
            claude = Path(td) / ".claude/skills/hwpx/scripts"
            legacy = Path(td) / ".codex/plugins/cache/m/prod/1.0.0/skills/hwpx/scripts"
            claude.mkdir(parents=True)
            legacy.mkdir(parents=True)
            (claude / "text.py").touch()
            (claude / "_common.py").touch()
            (legacy / "validate.py").touch()
            with mock.patch.dict("os.environ", {"HOME": td, "USERPROFILE": td}):
                self.assertEqual(rs.find_hwpx_scripts("validate.py"), legacy)
                self.assertEqual(rs.find_hwpx_scripts("text.py"), claude)
                with self.assertRaises(SystemExit):
                    rs.find_hwpx_scripts("validate.py", "text.py")
                (claude / "validate.py").touch()
                (claude / "_common.py").unlink()
                self.assertEqual(rs.find_hwpx_scripts("validate.py"), legacy)


class DiffFinalTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_unreadable_or_textless_pdf_is_not_comparable(self):
        from pypdf import PdfWriter
        garbage = self.root / "a.pdf"
        garbage.write_bytes(b"not a pdf")
        self.assertIsNone(rs.comparable_text(garbage))
        blank = self.root / "b.pdf"
        w = PdfWriter()
        w.add_blank_page(100, 100)
        with blank.open("wb") as fh:
            w.write(fh)
        self.assertIsNone(rs.comparable_text(blank))

    def test_failed_hwpx_extraction_is_not_comparable(self):
        f = self.root / "a.hwpx"
        f.write_bytes(b"x")
        with mock.patch.object(rs, "find_hwpx_scripts", return_value=self.root), \
                mock.patch.object(rs, "run_py", return_value=subprocess.CompletedProcess([], 1, "", "boom")):
            self.assertIsNone(rs.comparable_text(f))

    def test_expand_without_hwp_needs_no_plugin(self):
        src = self.root / "src"
        src.mkdir()
        (src / "a.pdf").write_bytes(b"x")
        with mock.patch.object(rs, "find_hwpx_scripts", side_effect=SystemExit("no plugin")):
            self.assertEqual([p.name for p in rs.expand(src, self.root / "w")], ["a.pdf"])

    def test_hwp_with_same_named_hwpx_sibling(self):
        src = self.root / "src"
        src.mkdir()
        (src / "제안요청서.hwp").write_bytes(b"hwp")
        (src / "제안요청서.hwpx").write_bytes(b"orig")

        def fake_convert(cmd, **kw):  # mirrors convert_hwp.ps1: refuses to overwrite, then writes X.hwpx
            target = Path(cmd[cmd.index("-Path") + 1]).with_suffix(".hwpx")
            if target.exists():
                return subprocess.CompletedProcess(cmd, 1, "", "Target already exists")
            target.write_bytes(b"converted")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(rs, "find_hwpx_scripts", return_value=self.root), \
                mock.patch.object(rs.subprocess, "run", side_effect=fake_convert):
            out = rs.expand(src, self.root / "w")
        self.assertEqual(sorted(p.read_bytes() for p in out), [b"converted", b"orig"])


if __name__ == "__main__":
    unittest.main()
