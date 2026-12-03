#!/usr/bin/env python3
"""Tests for change-log-compile scripts/collect_weekly_notes.py.

Run:  python3 -m pytest .claude/skills/change-log-compile/tests/ -q

NOTE: SKILL.md Step 2 수집 제외 기준 중 기술 용어 제거 규칙은
스크립트에 구현되어 있지 않다 — 서술 다듬기라 수동 판정이다.
자동 제외(`weekly_exclude: true` 플래그)는 스크립트 `is_excluded()`가
수행하며, 본 파일이 회귀 테스트한다. 실파일 대신
인메모리 문자열과 tmp_path만 쓴다.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve()
SCRIPTS = HERE.parents[1] / "scripts"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cw = _load("cw_collect", SCRIPTS / "collect_weekly_notes.py")


def test_cli_explicit_week_collects_that_week(tmp_path):
    area = tmp_path / "10_Areas" / "수업성적"
    area.mkdir(parents=True)
    for name, completed in (("requested", "2026-10-28"), ("previous", "2026-10-21")):
        (area / f"{name}.md").write_text(
            f"---\ntype: work\n---\n# {name}\n- [x] Done ✅ {completed}\n",
            encoding="utf-8",
        )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "collect_weekly_notes.py"),
         "--week", "2026-10-28", "--vault", str(tmp_path)],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    assert (data["week_start"], data["week_end"]) == ("2026-10-26", "2026-11-01")
    assert [n["title"] for n in data["notes"]] == ["requested"]


def test_cli_default_week_is_previous_full_week(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "collect_weekly_notes.py"), "--vault", str(tmp_path)],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    start, end = cw.prev_week_range()
    assert (data["week_start"], data["week_end"]) == (start.isoformat(), end.isoformat())


def test_parse_date_value_valid_and_invalid():
    assert cw.parse_date_value("2026-09-30") == date(2026, 9, 30)
    assert cw.parse_date_value("2026-09-30 12:00:00") == date(2026, 9, 30)
    assert cw.parse_date_value("not-a-date") is None
    assert cw.parse_date_value("") is None


def test_prev_week_range_is_mon_to_sun():
    mon, sun = cw.prev_week_range(date(2026, 10, 9))  # a Friday
    assert mon.weekday() == 0 and sun.weekday() == 6
    assert (sun - mon).days == 6
    assert (mon, sun) == (date(2026, 9, 28), date(2026, 10, 4))


def test_matched_date_inside_week_included():
    text = "---\ntype: work\n---\n# 성적 오류 수정\n- [x] 반영 ✅ 2026-09-30\n"
    assert cw.matched_date_in_range(text, date(2026, 9, 28), date(2026, 10, 4)) == "2026-09-30"


def test_matched_date_outside_week_excluded():
    text = "---\ntype: work\n---\n# 지난주 건\n- [x] 반영 ✅ 2026-09-20\n"
    assert cw.matched_date_in_range(text, date(2026, 9, 28), date(2026, 10, 4)) is None


def test_find_completed_todo_dates_checked_box_fallback():
    text = "- [x] 반영 📅 2026-09-29\n"
    assert cw.find_completed_todo_dates(text) == [date(2026, 9, 29)]
    assert cw.find_completed_todo_dates("- [ ] 미완료 📅 2026-09-29\n") == []


def test_category_map_known_areas():
    assert cw.CATEGORY_MAP["수업성적"] == "학사"
    assert cw.CATEGORY_MAP["교수업적"] == "행정"
    assert cw.CATEGORY_MAP["AI플랫폼"] == "공통"
    for area in ("부속공통", "사도교육원", "종합교육연수원", "인권센터", "장애학생지원센터", "정보전산원", "교수지원과", "대학본부"):
        assert cw.CATEGORY_MAP[area] == "부속"
    assert cw.infer_area_from_tag("#업무/행정/사도교육원") == "사도교육원"
    assert cw.infer_area_from_tag("#업무/부속/대학본부/QS") == "대학본부"


def test_infer_area_from_tag_alias_and_two_level():
    assert cw.infer_area_from_tag("#업무/수업/성적관리") == "수업성적"
    assert cw.infer_area_from_tag("#업무/학사/수업성적/성적관리") == "수업성적"
    assert cw.infer_area_from_tag("태그 없음") is None


def test_collect_14changes_classifies_attached_tags(tmp_path):
    folder = tmp_path / "14_Changes" / "improvement"
    folder.mkdir(parents=True)
    cases = {
        "legacy": ("#업무/기타/사도교육원/외박신청", "사도교육원", "부속"),
        "current": ("#업무/부속/인권센터", "인권센터", "부속"),
        "other": ("#업무/기타/수업성적", "기타", "기타"),
    }
    for name, (tag, _, _) in cases.items():
        (folder / f"{name}.md").write_text(
            f"---\ntype: change\n---\n# {name}\n{tag}\n- [x] Done ✅ 2026-09-30\n",
            encoding="utf-8",
        )

    notes, excluded = cw.collect_14changes(tmp_path, date(2026, 9, 28), date(2026, 10, 4))

    assert {note["title"]: (note["tag"], note["area"], note["category"]) for note in notes} == cases
    assert excluded == []


def test_collect_10areas_tmp_path_week_filter(tmp_path):
    area = tmp_path / "10_Areas" / "수업성적"
    area.mkdir(parents=True)
    (area / "in.md").write_text(
        "---\ntype: work\n---\n# 주내 완료\n- [x] 반영 ✅ 2026-09-30\n#업무/수업성적/성적관리\n",
        encoding="utf-8",
    )
    (area / "out.md").write_text(
        "---\ntype: work\n---\n# 범위 밖\n- [x] 반영 ✅ 2026-09-20\n#업무/수업성적/성적관리\n",
        encoding="utf-8",
    )
    got, excluded = cw.collect_10areas(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    titles = [n["title"] for n in got]
    assert "주내 완료" in titles and "범위 밖" not in titles
    assert excluded == []
    assert got[0]["category"] == "학사"


def test_collect_10areas_excludes_only_flagged_notes_in_week(tmp_path):
    area = tmp_path / "10_Areas" / "수업성적"
    area.mkdir(parents=True)
    flagged = "---\ntype: work\nweekly_exclude: true\n---\n# t\n- [x] 반영 ✅ {}\n"
    (area / "in.md").write_text(flagged.format("2026-09-30"), encoding="utf-8")
    (area / "old.md").write_text(flagged.format("2026-08-01"), encoding="utf-8")
    got, excluded = cw.collect_10areas(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    assert got == []
    assert excluded == [str(area / "in.md")]


def test_is_excluded_flag_variants():
    assert cw.is_excluded("---\nweekly_exclude: true\n---\n# t\n") is True
    assert cw.is_excluded("---\nweekly_exclude: yes\n---\n# t\n") is True
    assert cw.is_excluded("---\nweekly_exclude: True\n---\n# t\n") is True
    assert cw.is_excluded("---\ntype: work\n---\n# t\n") is False
    assert cw.is_excluded("---\nweekly_exclude: false\n---\n# t\n") is False


def test_collect_10areas_skips_flagged_and_counts(tmp_path):
    area = tmp_path / "10_Areas" / "수업성적"
    area.mkdir(parents=True)
    (area / "in.md").write_text(
        "---\ntype: work\n---\n# 주내 완료\n- [x] 반영 ✅ 2026-09-30\n#업무/수업성적/성적관리\n",
        encoding="utf-8",
    )
    (area / "skip.md").write_text(
        "---\ntype: work\nweekly_exclude: true\n---\n# 1회성 처리\n- [x] 반영 ✅ 2026-09-30\n#업무/수업성적/성적관리\n",
        encoding="utf-8",
    )
    got, excluded = cw.collect_10areas(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    titles = [n["title"] for n in got]
    assert "주내 완료" in titles and "1회성 처리" not in titles
    assert len(excluded) == 1


def test_collect_14changes_skips_flagged(tmp_path):
    sub = tmp_path / "14_Changes" / "improvement" / "2026"
    sub.mkdir(parents=True)
    (sub / "skip.md").write_text(
        "---\ntype: improvement\nweekly_exclude: true\n---\n# 미완료 개발\n- [x] 반영 ✅ 2026-09-30\n#업무/수업성적/성적관리\n",
        encoding="utf-8",
    )
    got, excluded = cw.collect_14changes(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    assert got == [] and len(excluded) == 1


def test_collect_project_changes_reads_only_change_notes(tmp_path):
    base = tmp_path / "12_Projects" / "2026" / "보안감사후속" / "PATIS 보안 감사 후속 조치"
    theme = base / "1. T5 파일 처리 경로 confinement"
    record = base / "0. 감사·조치 기록"
    theme.mkdir(parents=True)
    record.mkdir(parents=True)
    (theme / "fix.md").write_text(
        "---\ntype: change\nchange_type: improvement\nstatus: open\n---\n"
        "# 경로 가드\n- [x] 코드 조치 ✅ 2026-09-30\n#업무/개발공통/보안\n",
        encoding="utf-8",
    )
    # Hubs and record notes are type: project and carry moved history — never collected.
    (record / "_PATIS 감사·조치 기록.md").write_text(
        "---\ntype: project\nstatus: active\n---\n# 기록\n- [x] 옛 일정 ✅ 2026-09-30\n",
        encoding="utf-8",
    )
    (base / "_PATIS 보안 감사 후속 조치.md").write_text(
        "---\ntype: project\nstatus: active\n---\n# 허브\n- [x] 일정 ✅ 2026-09-30\n",
        encoding="utf-8",
    )
    got, excluded = cw.collect_project_changes(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    assert [n["title"] for n in got] == ["경로 가드"]
    assert got[0]["area"] == "개발공통" and got[0]["category"] == "공통"
    assert got[0]["source"] == "12_Projects/보안감사후속"
    assert excluded == []


def test_collect_project_changes_respects_week_and_flag(tmp_path):
    theme = tmp_path / "12_Projects" / "2026" / "보안감사후속" / "sugang 보안 감사 후속 조치" / "1. D 수강신청 로직"
    theme.mkdir(parents=True)
    (theme / "old.md").write_text(
        "---\ntype: change\n---\n# 지난주 밖\n- [x] 반영 ✅ 2026-09-01\n#업무/수강신청\n", encoding="utf-8"
    )
    (theme / "skip.md").write_text(
        "---\ntype: change\nweekly_exclude: true\n---\n# 제외\n- [x] 반영 ✅ 2026-09-30\n#업무/수강신청\n",
        encoding="utf-8",
    )
    got, excluded = cw.collect_project_changes(tmp_path, date(2026, 9, 28), date(2026, 10, 4))
    assert got == [] and len(excluded) == 1


def test_cli_includes_project_change_notes(tmp_path):
    theme = tmp_path / "12_Projects" / "2026" / "보안감사후속" / "webservice 보안 감사 후속 조치" / "3. A 인증"
    theme.mkdir(parents=True)
    (theme / "a.md").write_text(
        "---\ntype: change\n---\n# 로그인 제한\n- [x] 조치 ✅ 2026-10-28\n#업무/개발공통/보안\n", encoding="utf-8"
    )
    out = subprocess.run(
        [sys.executable, str(SCRIPTS / "collect_weekly_notes.py"),
         "--week", "2026-10-28", "--vault", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    data = json.loads(out.stdout)
    assert [n["title"] for n in data["notes"]] == ["로그인 제한"]


def test_body_flag_does_not_exclude_note():
    text = '---\ntype: work\n---\n# Flag documentation\nweekly_exclude: true\n'
    assert cw.is_excluded(text) is False


def test_frontmatter_flag_with_yaml_comment_excludes_note():
    text = '---\ntype: work\nweekly_exclude: true # one-time processing\n---\n# t\n'
    assert cw.is_excluded(text) is True


def test_extract_title_strips_change_note_date_and_system_prefix():
    text = "---\ntype: change\n---\n# 2026-11-19 PATIS hl_3020701_u 전자출석부 강의일자 기본값 개선\n"
    assert cw.extract_title(text, Path("x.md")) == "hl_3020701_u 전자출석부 강의일자 기본값 개선"
    text = "# 2026-10-23 홈페이지 게시글 대표 URL canonical 적용\n"
    assert cw.extract_title(text, Path("x.md")) == "게시글 대표 URL canonical 적용"


def test_extract_title_keeps_free_titles():
    assert cw.extract_title("# 202606_강의평가 삭제 요청\n", Path("x.md")) == "202606_강의평가 삭제 요청"
    assert cw.extract_title("no heading", Path("_수강신청 로그 개선.md")) == "수강신청 로그 개선"
    # H1이 없으면 파일명으로 대신하고, 그 파일명도 같은 규칙으로 접두를 뗀다
    assert cw.extract_title("no heading", Path("_2026-11-19 PATIS 저장 오류.md")) == "저장 오류"
