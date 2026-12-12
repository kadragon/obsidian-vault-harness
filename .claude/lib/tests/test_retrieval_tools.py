import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import due_date_rules  # noqa: E402
from vault_path import VaultPath  # noqa: E402
import note_rules  # noqa: E402
import todo  # noqa: E402
import wiki_log  # noqa: E402


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- catalog -----------------------------------------------------------------

def test_catalog_parse_reads_template_summary_callout():
    text = ("---\ntype: change\nstatus: open\n---\n\n# 제목\n\n"
            "> [!danger] 인시던트 요약\n> 저장 시 ORA-01400.\n> 원인은 YEAR 누락.\n\n- #업무/졸업\n")
    assert catalog.parse(text) == ("change", "open", "#업무/졸업", "저장 시 ORA-01400. 원인은 YEAR 누락.")


def test_catalog_parse_falls_back_to_first_prose_line():
    text = "---\ntype: source\n---\n# 제목\n\n- 목록\n본문 첫 문장은 충분히 길어서 요약으로 쓰인다.\n"
    assert catalog.parse(text)[3] == "본문 첫 문장은 충분히 길어서 요약으로 쓰인다."


def test_catalog_refresh_rereads_only_changed_files(tmp_path):
    note = write(tmp_path / "10_Areas/학사/202612_요청.md",
                 "---\ntype: work\nstatus: open\n---\n> [!abstract] 한 줄 요약\n> 첫 요약\n")
    cache = tmp_path / "cache"
    rows = catalog.refresh(tmp_path, cache)
    assert rows["10_Areas/학사/202612_요청.md"][5] == "첫 요약"
    note.write_text("---\ntype: work\nstatus: closed\n---\n> [!abstract] 한 줄 요약\n> 바뀐 요약 문장\n",
                    encoding="utf-8")
    rows = catalog.refresh(tmp_path, cache)
    assert rows["10_Areas/학사/202612_요청.md"][3:] == ["closed", "", "바뀐 요약 문장"]


def test_catalog_search_ands_terms_and_hides_archive_by_default(tmp_path):
    write(tmp_path / "10_Areas/학사/202612_수강신청 오류.md", "---\ntype: work\nstatus: open\n---\n")
    write(tmp_path / "90_Archive/학사/202401_수강신청 오류.md", "---\ntype: work\nstatus: closed\n---\n")
    rows = catalog.refresh(tmp_path, tmp_path / "cache")
    assert [r.split("\t")[0] for r in catalog.search(rows, ["수강신청", "오류"])] == [
        "10_Areas/학사/202612_수강신청 오류.md"]
    assert len(catalog.search(rows, ["수강신청"], archive=True)) == 2
    assert catalog.search(rows, ["수강신청"], status="closed") == []
    assert len(catalog.search(rows, [], path="90_Archive/")) == 1


# --- todo --------------------------------------------------------------------

def test_todo_collects_open_tasks_outside_fences(tmp_path):
    write(tmp_path / "10_Areas/학사/a.md",
          "- [ ] 마감 지남 📅 2026-12-01\n- [x] 끝남 📅 2026-12-01\n"
          "```\n- [ ] 코드 안 📅 2026-12-01\n```\n> - [ ] 예정 ⏳ 2026-12-20\n- [ ] 날짜 없음\n")
    rows = todo.collect(tmp_path)
    assert [(r["text"], r["kind"]) for r in rows] == [
        ("마감 지남", "due"), ("예정", "sched"), ("날짜 없음", "")]
    today = date(2026, 12, 11)
    assert [r["text"] for r in todo.select(rows, today=today, days=7, undated=False, everything=False)] == ["마감 지남"]
    assert [r["text"] for r in todo.select(rows, today=today, days=10, undated=False, everything=False)] == ["마감 지남", "예정"]
    assert [r["text"] for r in todo.select(rows, today=today, days=7, undated=True, everything=False)] == ["날짜 없음"]


def test_date_checks_and_lookup_keep_source_lines_after_quoted_fence(tmp_path):
    rel = "10_Areas/work.md"
    text = ("> ~~~~md\n> ~~~\n> - [ ] Example\n> ~~~~ trailing\n"
            "> - [ ] Still hidden\n> ~~~~~\n> 1. [ ] Visible\n- [X] Done\n")
    write(tmp_path / rel, text)
    assert [(row["line"], row["text"]) for row in todo.collect(tmp_path)] == [(7, "Visible")]
    assert [n for n, _ in due_date_rules.check(VaultPath(rel), text)] == [7, 8]


# --- wiki_log ----------------------------------------------------------------

LOG = ("---\ntype: wiki\n---\n\n# LLM Wiki Log\n\n"
       "## [2026-12-02] ingest | 이번 달\n\n- 본문\n\n"
       "## [2026-11-30] change | 지난달\n\n- 2026-11-30 #closed [[10_Areas/학사/202611_x]] — 학사 종결\n\n"
       "## 2026-10-03 — 대시 표기\n\n```\n## 펜스 안 제목\n```\n\n"
       "## 날짜 없는 섹션\n\n- 유지\n")


def test_wiki_log_rotate_moves_past_months_and_keeps_every_line(tmp_path):
    live = write(tmp_path / "_Wiki/log.md", LOG)
    res = wiki_log.rotate(tmp_path, today=date(2026, 12, 11))
    assert res["moved"] == {"2026-10": 1, "2026-11": 1}
    kept = live.read_text(encoding="utf-8")
    assert "이번 달" in kept and "날짜 없는 섹션" in kept and "지난달" not in kept
    oct_text = (tmp_path / "_Wiki/log/log-2026-10.md").read_text(encoding="utf-8")
    assert "## 펜스 안 제목" in oct_text
    moved = "".join(p.read_text(encoding="utf-8") for p in wiki_log.log_files(tmp_path))
    for line in LOG.splitlines()[5:]:
        assert line in moved
    assert wiki_log.rotate(tmp_path, today=date(2026, 12, 11))["moved"] == {}


def test_wiki_log_rotate_waits_for_status_sync_lock(tmp_path):
    write(tmp_path / "_Wiki/log.md", LOG)
    write(tmp_path / "_Wiki/.status-sync-log.lock", "")
    assert wiki_log.rotate(tmp_path, today=date(2026, 12, 11))["skipped"]
    assert not (tmp_path / "_Wiki/log").exists()


def test_reorg_archive_reads_close_dates_from_rotated_archives(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/vault-clean/scripts"))
    import reorg_archive
    note = write(tmp_path / "10_Areas/학사/202611_x.md", "---\nstatus: closed\n---\n")
    write(tmp_path / "_Wiki/log.md", LOG)
    wiki_log.rotate(tmp_path, today=date(2026, 12, 11))
    res = reorg_archive.find_closed(tmp_path, wiki_log.log_files(tmp_path), date(2027, 3, 1), 90,
                                    tmp_path / "90_Archive")
    assert [c["current"] for c in res["candidates"]] == [str(note)]


def test_wiki_log_files_lists_archives_before_live_log(tmp_path):
    write(tmp_path / "_Wiki/log.md", LOG)
    wiki_log.rotate(tmp_path, today=date(2026, 12, 11))
    assert [p.name for p in wiki_log.log_files(tmp_path)] == ["log-2026-10.md", "log-2026-11.md", "log.md"]


# --- note_rules Check 7 --------------------------------------------------------

WORK = "---\ntype: work\nstatus: open\n---\n\n# 제목\n\n{summary}## 관련\n\n- #업무/학사\n\n## 할 일\n\n- [ ] x\n"


def _summary_findings(path, text):
    return [v for v in note_rules.check(path, text) if v.startswith("요약 callout")]


def test_work_note_without_summary_callout_is_flagged():
    path = "10_Areas/학사/202612_요청.md"
    assert _summary_findings(path, WORK.format(summary=""))
    assert not _summary_findings(path, WORK.format(summary="> [!abstract] 한 줄 요약\n> 요약.\n\n"))


def test_incident_summary_title_satisfies_check():
    text = ("---\ntype: change\nchange_type: incident\nstatus: open\n---\n\n"
            "> [!danger] 인시던트 요약\n> 요약.\n\n- #업무/학사\n")
    path = "14_Changes/incident/2026/하반기/2026-12-01 PATIS hg_1 요약.md"
    assert not _summary_findings(path, text)
    assert _summary_findings(path, text.replace("> [!danger] 인시던트 요약\n> 요약.\n", ""))


def test_deadline_windows_and_start_override(tmp_path):
    write(tmp_path / "10_Areas/work.md",
          "- [ ] Monday 📅 2026-12-21\n"
          "- [ ] Sunday 📅 2026-12-20\n"
          "- [ ] Early 🛫 2026-12-01 ⏳ 2026-12-19 📅 2026-12-21\n"
          "- [ ] Deferred 🛫 2026-12-22 📅 2026-12-21\n"
          "- [ ] Planned ⏳ 2026-12-14 📅 2026-12-21\n"
          "- [ ] Later start 🛫 2026-12-22 ⏳ 2026-12-01\n"
          "- [ ] Start only 🛫 2026-12-08\n"
          "- [ ] Cancelled ❌ 📅 2026-12-21\n")
    rows = todo.collect(tmp_path)

    def shown(day, days=0):
        today = date(2026, 12, day)
        return {r["text"]: todo.status(r, today) for r in todo.select(
            rows, today=today, days=days, undated=False, everything=False)}

    assert "Monday" not in shown(9, None)
    assert shown(10, None)["Monday"] == "next"
    assert shown(15) == {"Early": "active", "Planned": "active", "Start only": "active"}
    assert shown(16) == shown(19) == {**shown(15), "Monday": "active", "Sunday": "active"}
    assert shown(20)["Sunday"] == "today"
    assert shown(21)["Deferred"] == "today"
    assert shown(22)["Monday"] == "late"


def test_preview_checks_planned_dates_even_with_a_distant_deadline(tmp_path):
    write(tmp_path / "10_Areas/work.md",
          "- [ ] Start 🛫 2026-12-14 📅 2026-12-31\n"
          "- [ ] Scheduled ⏳ 2026-12-19 📅 2026-12-31\n"
          "- [ ] Deferred 🛫 2026-12-20 ⏳ 2026-12-14 📅 2026-12-31\n")
    rows = todo.collect(tmp_path)

    def shown(days):
        return {r["text"] for r in todo.select(
            rows, today=date(2026, 12, 12), days=days, undated=False, everything=False)}

    assert shown(None) == shown(7) == {"Start", "Scheduled"}
    assert shown(2) == {"Start"}
    assert shown(0) == set()
