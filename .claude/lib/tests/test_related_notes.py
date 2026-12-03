import json
import subprocess
import sys
import unicodedata
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "related_notes.py"


def note(vault, path, text, type_="work", fields=""):
    target = vault / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"---\ntype: {type_}\n{fields}---\n{text}", encoding="utf-8")
    return target


def candidates(vault, draft, *args):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), str(draft) if isinstance(draft, Path) else "-",
         "--vault", str(vault), *args],
        input=None if isinstance(draft, Path) else draft,
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return json.loads(completed.stdout)["candidates"]


def kinds(row):
    return {reason["kind"]: reason["values"] for reason in row["reasons"]}


def test_cli_ranks_independent_evidence_and_excludes_source(tmp_path):
    draft = note(tmp_path, "10_Areas/학사/초안.md",
                 "# PATIS\n#부서/테스트팀/주무관_홍길동\n테스트팀-42(2026. 12. 1.) "
                 "[PR](https://git.example.test/demo/vault/pulls/42) `ab_1234567_u`")
    peer = note(tmp_path, "14_Changes/improvement/같은 화면.md",
                "#업무/학사\n#부서/테스트팀/주무관_홍길동\n테스트팀 - 42 "
                "https://git.example.test/demo/vault/pulls/42",
                type_="change", fields="system: PATIS\nscreen_id: ab_1234567_u\ndoc_date: 2026-12-01\n")
    note(tmp_path, "_Wiki/topics/학사-운영-MOC.md", "MOC", type_="wiki")
    note(tmp_path, "14_Changes/incident/다른 화면.md", "# PATIS", type_="change")
    note(tmp_path, "90_Archive/이전 문서.md", "테스트팀-42")
    note(tmp_path, "10_Areas/학사/첨부/설명.md", "테스트팀-42")
    note(tmp_path, "10_Areas/학사/참고 문서.md", "테스트팀-42", type_="reference")

    rows = candidates(tmp_path, draft)
    assert [row["path"] for row in rows] == [
        peer.relative_to(tmp_path).as_posix(), "_Wiki/topics/학사-운영-MOC.md",
        "14_Changes/incident/다른 화면.md",
    ]
    assert set(kinds(rows[0])) == {
        "screen_id", "issue_pr", "document_number", "person", "department", "domain_moc", "system"
    }
    assert rows[0]["link"] == "[[14_Changes/improvement/같은 화면]]"
    assert candidates(tmp_path, draft, "--limit", "1") == rows[:1]


def test_namespaces_and_years_keep_same_numbers_separate(tmp_path):
    draft = (
        "# PATIS\n#업무/학사\nPR #45 https://github.com/demo/one/pull/45\n"
        "이슈 #9\n테스트팀-42(2026. 12. 1.)"
    )
    note(tmp_path, "10_Areas/학사/다른저장소.md",
         "# PATIS\nPR #45 https://github.com/demo/two/pull/45\n테스트팀-42(2025. 12. 1.)")
    note(tmp_path, "10_Areas/학사/번호만.md", "# PATIS\nPR #45, issue #9")
    note(tmp_path, "10_Areas/다른업무/다른도메인.md", "# PATIS\nissue #9")
    note(tmp_path, "10_Areas/학사/PR과이슈.md", "# PATIS\nhttps://github.com/demo/one/issues/45")
    result = {Path(row["path"]).stem: kinds(row) for row in candidates(tmp_path, draft)}
    assert result["번호만"]["issue_pr"] == ["issue#9"]
    for key in ("다른저장소", "다른도메인", "PR과이슈"):
        assert "issue_pr" not in result[key]
    assert "document_number" not in result["다른저장소"]


def test_normalizes_nfd_and_ignores_sample_tags_and_code(tmp_path):
    nfd = unicodedata.normalize("NFD", "학사-운영-MOC.md")
    note(tmp_path, f"_Wiki/topics/{nfd}", "MOC", type_="wiki")
    note(tmp_path, "12_Projects/가/동명.md", "#업무/학사", type_="project")
    note(tmp_path, "12_Projects/나/동명.md", "#업무/학사", type_="project")
    note(tmp_path, "12_Projects/다/무관.md", "#부서/테스트팀", type_="project")
    note(tmp_path, "14_Changes/incident/스크린.md", "`ab_1234567_u`", type_="change")

    rows = candidates(tmp_path, "`#부서/테스트팀`\n~~~\nab_1234567_u\n~~~\n#업무/학사")
    assert [row["link"] for row in rows] == [
        "[[_Wiki/topics/학사-운영-MOC]]", "[[12_Projects/가/동명]]", "[[12_Projects/나/동명]]"
    ]


def test_equal_scores_prefer_recent_notes_then_path(tmp_path):
    note(tmp_path, "10_Areas/학사/202611_이전.md", "#업무/학사")
    note(tmp_path, "10_Areas/학사/202612_가.md", "#업무/학사")
    note(tmp_path, "10_Areas/학사/202612_나.md", "#업무/학사")
    rows = candidates(tmp_path, "#업무/학사")
    assert [Path(row["path"]).stem for row in rows] == ["202612_가", "202612_나", "202611_이전"]
