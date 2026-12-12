import json
import subprocess
import sys
import unicodedata
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "related_notes.py"
sys.path.insert(0, str(SCRIPT.parent))
import related_notes  # noqa: E402


def note(vault, path, text, type_="work", fields=""):
    target = vault / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"---\ntype: {type_}\n{fields}---\n{text}", encoding="utf-8")
    return target


def candidates(vault, draft):
    return related_notes.rank_candidates(vault, draft, source=None, domain="", limit=10)


def cli_candidates(vault, draft, *args):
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

    rows = cli_candidates(tmp_path, draft)
    assert [row["path"] for row in rows] == [
        peer.relative_to(tmp_path).as_posix(), "_Wiki/topics/학사-운영-MOC.md",
        "14_Changes/incident/다른 화면.md",
    ]
    assert set(kinds(rows[0])) == {
        "screen_id", "issue_pr", "document_number", "person", "department", "domain_moc", "system"
    }
    assert rows[0]["link"] == "[[14_Changes/improvement/같은 화면]]"
    assert cli_candidates(tmp_path, draft, "--limit", "1") == rows[:1]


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
    result = {Path(row["path"]).stem: kinds(row) for row in cli_candidates(tmp_path, draft)}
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



def test_document_number_alone_matches_office_ending_in_cheo(tmp_path):
    reference = "테스트처-1234(2026. 3. 12.)"
    note(tmp_path, "10_Areas/가/원문.md", reference)
    rows = candidates(tmp_path, f"문서번호: {reference}")
    assert len(rows) == 1
    assert kinds(rows[0]) == {"document_number": ["테스트처-1234"]}


def test_system_name_followed_by_korean_particle_preserves_local_issue_match(tmp_path):
    note(tmp_path, "10_Areas/학사/기존.md", "# PATIS에서 수정\nPR #9")
    note(tmp_path, "10_Areas/학사/연계.md", "# PATIS연계서비스\nPR #9")
    rows = candidates(tmp_path, "# PATIS에만 적용\n#업무/학사\nPR #9")
    assert kinds(rows[0])["issue_pr"] == ["pr#9"]
    assert "issue_pr" not in kinds(rows[1])


def test_canonically_equivalent_source_path_is_excluded(tmp_path, monkeypatch):
    nfd = unicodedata.normalize("NFD", "10_Areas/학사/기존.md")
    saved = note(tmp_path, nfd, "#업무/학사")
    source = tmp_path / "10_Areas/학사/기존.md"
    monkeypatch.setattr(related_notes, "markdown_paths", lambda _: [saved])
    assert related_notes.rank_candidates(tmp_path, "#업무/학사", source, "", 10) == []


def test_incomplete_or_placeholder_tags_provide_no_matching_signal(tmp_path):
    note(tmp_path, "12_Projects/예시/기존.md", "#업무/학\n#부서/시험", type_="project")
    draft = "#업무/학사/{하위영역}\n#업무/학사/\n#부서/시험실/{직급}_{이름}"
    assert candidates(tmp_path, draft) == []



def test_dated_cross_reference_does_not_remove_primary_document_year(tmp_path):
    note(tmp_path, "12_Projects/예시/전년도.md", "테스트팀-9(2025. 5. 12.)", type_="project")
    note(tmp_path, "12_Projects/예시/올해.md", "테스트팀-9(2026. 5. 12.)", type_="project")
    draft = "---\ndoc_date: 2026-05-12\n---\n테스트팀-9와 테스트처-42(2025. 5. 12.)"
    rows = candidates(tmp_path, draft)
    assert [row["path"] for row in rows] == ["12_Projects/예시/올해.md"]


def test_incomplete_person_tag_matches_department_only(tmp_path):
    note(tmp_path, "12_Projects/예시/기존.md", "#부서/테스트처/주무관_", type_="project")
    rows = candidates(tmp_path, "#부서/테스트처/주무관_")
    assert kinds(rows[0]) == {"department": ["테스트처"]}


def test_department_assistant_tags_match_at_four_levels(tmp_path):
    tag = "#부서/학과/테스트학과/조교_홍길동"
    note(tmp_path, "12_Projects/예시/조교.md", tag, type_="project")
    rows = candidates(tmp_path, tag)
    assert kinds(rows[0])["person"] == ["학과/테스트학과/조교_홍길동"]


def test_primary_date_and_dated_reference_with_same_number_both_match(tmp_path):
    note(tmp_path, "12_Projects/예시/전년도.md", "테스트팀-9(2025. 5. 12.)", type_="project")
    note(tmp_path, "12_Projects/예시/올해.md", "테스트팀-9(2026. 5. 12.)", type_="project")
    draft = "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-9\n전년도: 테스트팀-9(2025. 5. 12.)"
    assert {Path(row["path"]).stem for row in candidates(tmp_path, draft)} == {"전년도", "올해"}


def test_document_number_requires_years_with_a_repeated_cross_reference(tmp_path):
    for stem, text in (
        ("올해", "테스트팀-10(2026. 5. 12.)"),
        ("전년도", "테스트팀-10(2025. 5. 12.)"),
        ("연도없음", "테스트팀-10"),
        ("근거없음", "테스트팀-10(2026. 검토 중)"),
    ):
        note(tmp_path, f"12_Projects/예시/{stem}.md", text, type_="project")
    draft = (
        "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-10\n"
        "관련: 테스트팀-9(2025. 5. 12.)\n테스트팀-9에 따라 처리"
    )
    rows = candidates(tmp_path, draft)
    assert [Path(row["path"]).stem for row in rows] == ["올해"]
    assert kinds(rows[0]) == {"document_number": ["테스트팀-10"]}
    assert candidates(tmp_path, "테스트팀-10") == []
    assert candidates(tmp_path, draft + "\n테스트처-77") == []


def test_dated_reference_retains_year_when_date_has_a_qualifier(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    draft = (
        "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-10(2026. 5. 12.)\n"
        "관련: 테스트팀-9(2025. 5. 12. 시행)"
    )
    assert [Path(row["path"]).stem for row in candidates(tmp_path, draft)] == ["2025"]


def test_truncated_or_receipt_date_is_not_official_document_year(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    assert candidates(tmp_path, "관련: 테스트팀-9(2025. 5. 12.") == []
    draft = "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-9(2025. 5. 12. 접수)"
    assert [Path(row["path"]).stem for row in candidates(tmp_path, draft)] == ["2026"]


def test_yearless_references_never_match_any_year(tmp_path):
    for stem, text in (("2025", "테스트팀-10(2025. 5. 12.)"), ("2026", "테스트팀-10(2026. 5. 12.)"),
                       ("연도없음", "테스트팀-10")):
        note(tmp_path, f"12_Projects/예시/{stem}.md", text, type_="project")
    assert candidates(tmp_path, "관련: 테스트팀-10") == []


def test_same_number_with_and_without_date_keeps_only_the_stated_year(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    body = "관련: 테스트팀-9(2025. 5. 12.)\n테스트팀-9에 따라 처리"
    assert [Path(row["path"]).stem for row in candidates(tmp_path, body)] == ["2025"]


def test_doc_date_is_not_lent_to_a_repeated_cross_reference_without_ownership(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    body = "관련: 테스트팀-9(2025. 5. 12.)\n테스트팀-9에 따라 처리"
    draft = f"---\ndoc_date: 2026-05-12\n---\n{body}"
    assert [Path(row["path"]).stem for row in candidates(tmp_path, draft)] == ["2025"]
    for label in ("문서번호", "공문번호", "시행번호", "발신번호", "생산번호"):
        owned = f"---\ndoc_date: 2026-05-12\n---\n{label}: 테스트팀-9\n관련: 테스트팀-9(2025. 5. 12.)"
        assert {Path(row["path"]).stem for row in candidates(tmp_path, owned)} == {"2025", "2026"}
    received = "---\ndoc_date: 2026-05-12\n---\n접수번호: 테스트팀-9\n관련: 테스트팀-9(2025. 5. 12.)"
    assert [Path(row["path"]).stem for row in candidates(tmp_path, received)] == ["2025"]


def test_nested_parenthetical_dates_establish_no_issue_year(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    for reference in ("테스트팀-9(2025. 5. 12.(월))", "테스트팀-9(2025. 5. 12.(월) 접수)",
                      "테스트팀-9(시행 2025. 5. 12.(월), 전자)"):
        assert candidates(tmp_path, f"관련: {reference}") == []
        draft = f"---\ndoc_date: 2026-05-12\n---\n관련: {reference}"
        assert candidates(tmp_path, draft) == []
        owned = f"---\ndoc_date: 2026-05-12\n---\n문서번호: {reference}"
        assert [Path(row["path"]).stem for row in candidates(tmp_path, owned)] == ["2026"]


def test_ownership_label_must_open_its_line_or_cell(tmp_path):
    for year in (2025, 2026):
        note(tmp_path, f"12_Projects/예시/{year}.md", f"테스트팀-9({year}. 5. 12.)", type_="project")
    dated = "\n관련: 테스트팀-9(2025. 5. 12.)"
    for line in ("| 문서번호 | 테스트팀-9 |", "- **문서번호**: `테스트팀-9`", "> 1. 시행번호 테스트팀-9"):
        draft = f"---\ndoc_date: 2026-05-12\n---\n{line}{dated}"
        assert {Path(row["path"]).stem for row in candidates(tmp_path, draft)} == {"2025", "2026"}
    draft = f"---\ndoc_date: 2026-05-12\n---\n관련 공문번호: 테스트팀-9{dated}"
    assert [Path(row["path"]).stem for row in candidates(tmp_path, draft)] == ["2025"]


def test_parenthetical_years_that_are_not_dates_keep_the_doc_date_year(tmp_path):
    note(tmp_path, "12_Projects/예시/2026.md", "테스트팀-9(2026. 5. 12.)", type_="project")
    for tail in ("(2026학년도 성적 안내)", "(2026년 1학기)", "(학번 20231234)", "(총 2025건)"):
        draft = f"---\ndoc_date: 2026-05-12\n---\n테스트팀-9 {tail}"
        assert [Path(row["path"]).stem for row in candidates(tmp_path, draft)] == ["2026"]


def test_unreadable_date_on_another_number_blocks_the_doc_date_guess(tmp_path):
    note(tmp_path, "12_Projects/예시/관련.md", "테스트처-42(2026. 5. 12.)", type_="project")
    note(tmp_path, "12_Projects/예시/전년도.md", "테스트팀-9(2025. 5. 12.)", type_="project")
    for own in ("테스트팀-9(2026-05-12)", "테스트팀-9(2026. 5. 12. 전결)"):
        draft = f"---\ndoc_date: 2026-05-12\n---\n{own}\n관련: 테스트처-42"
        assert candidates(tmp_path, draft) == []
    draft = "---\ndoc_date: 2026-05-12\n---\n테스트팀-9(2025. 13. 45.)\n테스트팀-9에 따라"
    assert candidates(tmp_path, draft) == []


def test_labeled_dated_own_number_keeps_doc_date_off_other_numbers(tmp_path):
    note(tmp_path, "12_Projects/예시/2026.md", "테스트팀-9(2026. 5. 12.)", type_="project")
    draft = "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-10(2026. 5. 12.)\n관련: 테스트팀-9"
    assert candidates(tmp_path, draft) == []


def test_same_year_dated_number_keeps_doc_date_off_bare_reference(tmp_path):
    own = "12_Projects/예시/원문.md"
    note(tmp_path, own, "테스트팀-9(2026. 5. 11.)", type_="project")
    note(tmp_path, "12_Projects/예시/다른공문.md", "테스트처-42(2026. 5. 12.)", type_="project")
    draft = "---\ndoc_date: 2026-05-12\n---\n테스트팀-9(2026. 5. 11.)\n관련: 테스트처-42"
    assert [row["path"] for row in candidates(tmp_path, draft)] == [own]


def test_same_year_dated_reference_preserves_labeled_document_year(tmp_path):
    own = "12_Projects/예시/원문.md"
    reference = "12_Projects/예시/관련.md"
    note(tmp_path, own, "테스트팀-9(2026. 5. 12.)", type_="project")
    note(tmp_path, reference, "테스트처-42(2026. 5. 11.)", type_="project")
    draft = "---\ndoc_date: 2026-05-12\n---\n문서번호: 테스트팀-9\n관련: 테스트처-42(2026. 5. 11.)"
    assert {row["path"] for row in candidates(tmp_path, draft)} == {own, reference}
