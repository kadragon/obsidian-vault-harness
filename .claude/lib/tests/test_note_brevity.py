import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import note_rules

WORK = "10_Areas/학사/업무.md"
CHANGE = "14_Changes/improvement/2026/하반기/2026-12-03 PATIS 작업.md"
BASE = """<!-- concise-note -->
# 제목
> [!abstract] 한 줄 요약
> 파일 선택을 취소하면 기존 자료를 유지합니다.

## 관련
- #업무/학사
## 📌 현황
> [!info]+ 현황
> - 파일 선택을 취소할 수 있습니다.
> - 취소 시 기존 자료를 유지합니다.
> - 저장 실패 시 오류를 표시합니다.
## 할 일
## ✅ 처리 결과
> [!success]+ 처리 결과
> - 취소 시 기존 자료를 유지하도록 반영했습니다. ([PR](https://git.example.test/demo/vault/pulls/42))
> - <https://git.example.test/demo/vault/issues/42>
"""


def warnings(path, body, frontmatter="type: work\nstatus: open"):
    full = f"---\n{frontmatter}\n---\n\n{body}"
    return [message for message in note_rules.check(path, full) if message.startswith("간결성:")]


def test_accepts_callouts_inline_pr_and_link_only_lines():
    assert warnings(WORK, BASE) == []
    assert warnings(WORK, BASE.replace("파일 선택을 취소하면", "`file.js` 호출 v2.1에서")) == []
    assert warnings(WORK, BASE.split("## ✅ 처리 결과")[0] + "## 처리 결과\n> -\n") == []


def test_warns_for_multi_sentence_fact_count_and_delivery_metadata():
    bad = BASE.replace("기존 자료를 유지합니다.\n", "기존 자료를 유지합니다. 다시 선택합니다.\n", 1)
    bad = bad.replace("## 할 일", "> - 확인 항목 하나를 더 적습니다.\n## 할 일")
    bad += "> - 브랜치 `fix/import-data` 커밋 `abcd1234` CI 통과, 리뷰 지적 2건\n"
    result = warnings(WORK, bad)
    assert len(result) == 4
    assert "요약" in result[0] and "현황" in result[1] and "결과 한 줄" in result[2]
    assert "커밋" in result[3]


def test_metadata_in_callout_title_and_in_single_line_is_detected():
    assert warnings(WORK, BASE.replace("[!success]+ 처리 결과", "[!success]+ 처리 결과 (CI 통과)"))
    assert warnings(WORK, BASE.replace("반영했습니다.", "반영했습니다 (`a1bc2d3e`)."))


def test_brevity_is_scoped_to_marked_writers():
    bad = BASE.replace("기존 자료를 유지합니다.", "기존 자료를 유지합니다. 요약을 한 번 더 적습니다.", 1)
    assert warnings(WORK, bad.replace(note_rules.CONCISE_MARKER, "")) == []
    assert warnings(WORK, bad, "type: reference\nstatus: open") == []
    assert warnings("12_Projects/학사/업무.md", bad) == []
    assert warnings("10_Areas/학사/업무/분석자료.md", bad) == []
    assert warnings("10_Areas/과업심의/심의의견_예시.md", bad) == []
    frontmatter = "type: change\nchange_type: improvement\nstatus: open\nsystem: PATIS\ndate: 2026-12-03"
    assert warnings(CHANGE, bad, frontmatter)
    assert warnings(CHANGE.replace("improvement", "incident"), bad,
                    frontmatter.replace("improvement", "incident"))



def test_document_dates_do_not_count_as_sentence_boundaries():
    body = BASE.replace("파일 선택을 취소할 수 있습니다.",
                        "테스트처-1234(2026. 3. 12.)에 따라 자료를 제출합니다.")
    assert warnings(WORK, body) == []


def test_empty_result_warns_only_when_closed():
    body = BASE.split("## ✅ 처리 결과")[0] + "## 처리 결과\n> -\n"
    assert warnings(WORK, body) == []
    assert any("처리 결과" in msg for msg in warnings(WORK, body, "type: work\nstatus: closed"))


def test_outcome_may_describe_ci_or_documentation_changes():
    assert warnings(WORK, BASE.replace("취소 시 기존 자료를 유지하도록 반영했습니다.",
                                      "CI/CD 설정과 docs/conventions.md를 반영했습니다.")) == []


def test_subheadings_and_footer_do_not_count_as_content_lines():
    body = BASE.replace("> - 파일 선택을 취소할 수 있습니다.",
                        "### 세부\n> - 파일 선택을 취소할 수 있습니다.")
    assert warnings(WORK, body + "\n---\n\n별도 메모\n") == []
