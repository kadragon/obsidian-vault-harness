#!/usr/bin/env python3
"""Contract test: status-sync must parse BOTH legacy plain notes and the new
callout-styled notes from 99_Template/ identically.

Run:  python3 .claude/skills/status-sync/tests/test_contract.py
Exit 0 = contract holds.  Any AssertionError = a parser drifted from a template.

Covers:
  - checkbox counting works with and without a `> ` callout prefix
  - review section parsing treats an empty `> [!success]-` callout as NOT filled
  - bucket() classifies empty / in-progress / done-and-filled notes correctly
  - apply.add_todo inserts a `> - [ ]` line when the 할 일 section is a callout
  - every shipped template still carries its required `## ` headings
"""
from __future__ import annotations
import importlib.util
import json
import re
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve()
SCRIPTS = HERE.parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from note_sections import AREAS, CHANGES, StatusNote
VAULT = HERE.parents[4]
TEMPLATES = VAULT / "99_Template"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclass type resolution needs the module registered
    spec.loader.exec_module(mod)
    return mod


scan = _load("ss_scan", SCRIPTS / "scan.py")
apply = _load("ss_apply", SCRIPTS / "apply.py")

FAILURES: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILURES.append(msg)


def classify_body(body: str, profile=AREAS) -> dict:
    evidence = StatusNote(body, profile).review_evidence()
    info = {
        "todo_open": evidence.todo_open,
        "todo_done": evidence.todo_done,
        "result_filled": evidence.result_filled,
    }
    info["bucket"] = scan.bucket(info)
    return info


# ── legacy plain format (existing 10_Areas notes) ──────────────────────────
LEGACY_EMPTY = """
## 현황

-

## 할 일

- [ ] 📅 2026-07-01

## 처리 결과

-
"""
LEGACY_DONE = """
## 현황

- 처리 완료

## 할 일

- [x] 반영함

## 처리 결과

- 운영 반영 완료
"""

# ── new callout format (from redesigned templates) ─────────────────────────
NEW_EMPTY = """
## 현황

> [!info]+ 현황
> -

## 할 일

> [!todo]+ 할 일
> - [ ] 📅 2026-07-01

## 처리 결과

> [!success]- 처리 결과
> -
"""
NEW_INPROGRESS = """
## 할 일

> [!todo]+ 할 일
> - [x] 1차 반영
> - [ ] 검증 남음

## 처리 결과

> [!success]- 처리 결과
> -
"""
NEW_DONE = """
## 할 일

> [!todo]+ 할 일
> - [x] 반영함

## 처리 결과

> [!success]- 처리 결과
> - 운영 반영 완료
"""

# legacy still works
li = classify_body(LEGACY_EMPTY)
check(li["todo_open"] == 1 and li["bucket"] == "keep_open", f"legacy empty → {li}")
ld = classify_body(LEGACY_DONE)
check(ld["todo_done"] == 1 and ld["result_filled"] and ld["bucket"] == "auto_close",
      f"legacy done → {ld}")

# new callout format
ne = classify_body(NEW_EMPTY)
check(ne["todo_open"] == 1, f"new empty: open box not counted under callout → {ne}")
check(ne["result_filled"] is False,
      f"new empty: empty success-callout wrongly read as filled → {ne}")
check(ne["bucket"] == "keep_open", f"new empty bucket → {ne}")

ni = classify_body(NEW_INPROGRESS)
check(ni["todo_open"] == 1 and ni["todo_done"] == 1, f"new in-progress counts → {ni}")
check(ni["bucket"] == "keep_open", f"new in-progress bucket → {ni}")

nd = classify_body(NEW_DONE)
check(nd["todo_done"] == 1 and nd["todo_open"] == 0, f"new done counts → {nd}")
check(nd["result_filled"] is True, f"new done: filled callout not detected → {nd}")
check(nd["bucket"] == "auto_close", f"new done bucket → {nd}")

# ── 14_Changes "changes" profile: legacy emoji + new plain, both note kinds ──
# legacy improvement (emoji headings + filled code block ⇒ done)
LEGACY_IMPROVE_DONE = """
## 🏷 Todo

- [x] 반영

## 🛠 주요 코드

```sql
UPDATE t SET x = 1;
```
"""
ci = classify_body(LEGACY_IMPROVE_DONE, CHANGES)
check(ci["todo_done"] == 1 and ci["result_filled"] and ci["bucket"] == "auto_close",
      f"legacy emoji improvement → {ci}")

# legacy incident (할 일 + 처리 방안)
LEGACY_INCIDENT_DONE = """
## 할 일

- [x] 처리

## 처리 방안

- 파라미터 보정 후 재실행
"""
cinc = classify_body(LEGACY_INCIDENT_DONE, CHANGES)
check(cinc["result_filled"] and cinc["bucket"] == "auto_close",
      f"legacy incident (처리 방안) → {cinc}")

# new improvement from current _개선 template (callout sections)
NEW_IMPROVE_EMPTY = """
## 수정 사유

> [!question]+ 수정 사유
> -

## 할 일

> [!todo]+ 할 일
> - [ ] 📅 2026-07-01

## 처리 결과

> [!success]- 처리 결과
> -
"""
cne = classify_body(NEW_IMPROVE_EMPTY, CHANGES)
check(cne["todo_open"] == 1 and not cne["result_filled"]
      and cne["bucket"] == "keep_open", f"new improvement empty → {cne}")

NEW_IMPROVE_DONE = """
## 할 일

> [!todo]+ 할 일
> - [x] 반영

## 처리 결과

> [!success]- 처리 결과
> - 운영 반영 완료
"""
cnd = classify_body(NEW_IMPROVE_DONE, CHANGES)
check(cnd["todo_done"] == 1 and cnd["result_filled"]
      and cnd["bucket"] == "auto_close", f"new improvement done → {cnd}")

with tempfile.TemporaryDirectory() as d:
    original_vault = scan.VAULT
    scan.VAULT = Path(d)
    try:
        cases = (
            (AREAS, "_업무사안.md", "review", False),
            (CHANGES, "_개선.md", "review", False),
            (CHANGES, "_개선.md", "auto_close", True),
        )
        for profile, template, expected, fill_result in cases:
            note = (TEMPLATES / template).read_text(encoding="utf-8")
            note = note.replace("## 할 일\n", "## 할 일\n\n- [x] 반영 완료\n", 1)
            if fill_result:
                note = note.replace("> [!success]+ 처리 결과\n> -",
                                    "> [!success]+ 처리 결과\n> - 검증 완료", 1)
            path = scan.VAULT / profile.folder / template
            path.parent.mkdir(exist_ok=True)
            path.write_text(note, encoding="utf-8")
            actual = scan.bucket(scan.classify(path, profile))
            check(actual == expected, f"{template}, filled={fill_result}: {actual} != {expected}")
    finally:
        scan.VAULT = original_vault


check(StatusNote("## 처리 결과\n<!-- 안내 --> 운영 반영 완료\n", AREAS).review_evidence().result_filled,
      "visible result after the template comment was discarded")
check(StatusNote("## 처리 결과\n<!-- 안내\n --> 운영 반영 완료\n", AREAS).review_evidence().result_filled,
      "visible result after a multiline template comment was discarded")
check(not StatusNote("## 처리 결과\n> ```text\n> ```\n", AREAS).review_evidence().result_filled,
      "empty quoted code fence counted as a result")
check(not StatusNote("```md\n## 처리 결과\nexample\n```\n", CHANGES).review_evidence().result_filled,
      "result heading in a fenced example counted as a real section")


with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    path = root / AREAS.folder / "review.md"
    path.parent.mkdir()
    context = "실제 업무 현황\n```text\n## 섹션 안의 예제\n```\n후속 확인"
    path.write_text(
        "---\nstatus: open\n---\n"
        "```md\n## 현황\n펜스 안의 예제\n```\n"
        "<!--\n## 현황\n템플릿 주석\n-->\n"
        f"## 현황\n{context}\n"
        "<!--\n## 숨은 예제\n담당자 회신 대기\n-->\n"
        "## 할 일\n- [x] 확인\n"
        "## 할 일\n- [x] 반영\n",
        encoding="utf-8",
    )
    bundle = root / "review.jsonl"
    stdout = StringIO()
    with patch.multiple(scan, VAULT=root, BUNDLE_PATH=bundle), redirect_stdout(stdout):
        check(scan.main() == 0, "scan did not produce a review bundle")
    output = json.loads(stdout.getvalue())
    check(output["review"] == [{"path": str(path.relative_to(root)), "result_filled": False}],
          f"review bucket changed: {output}")
    row = json.loads(bundle.read_text(encoding="utf-8"))
    check(row["status_excerpt"] == context,
          f"wrong context in review bundle: {row['status_excerpt']!r}")
    expected_todos = "- [x] 확인\n\n- [x] 반영"
    check(row["todo_excerpt"] == expected_todos,
          f"wrong task order in review bundle: {row['todo_excerpt']!r}")

    full_stdout = StringIO()
    with patch.multiple(scan, VAULT=root, BUNDLE_PATH=bundle), redirect_stdout(full_stdout):
        with patch.object(sys, "argv", ["scan.py", "--full"]):
            check(scan.main() == 0, "full scan failed")
    full = json.loads(full_stdout.getvalue())["review"][0]
    check(full["todo_open"] == 0 and full["todo_done"] == 2,
          f"full scan did not count both task sections: {full}")
    check(full["todo_excerpt"] == expected_todos,
          "full scan and review bundle task evidence differ")


# ── apply.add_todo into a callout 할 일 section ─────────────────────────────
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "n.md"
    f.write_text(
        "---\ntype: work\nstatus: open\ndate modified: 2026-01-01 00:00:00\n---\n"
        "# T\n\n## 할 일\n\n> [!todo]+ 할 일\n> - [ ] 기존\n\n## 처리 결과\n\n- \n",
        encoding="utf-8",
    )
    ok, msg = apply.add_todo(f, "신규 작업")
    out = f.read_text(encoding="utf-8")
    check(ok, f"add_todo failed: {msg}")
    check("> - [ ] 신규 작업" in out,
          f"add_todo did not insert callout-prefixed line:\n{out}")
    new_line = next((line for line in out.splitlines() if "신규 작업" in line), "")
    check(bool(re.search(r"➕ \d{4}-\d{2}-\d{2}$", new_line)),
          f"add_todo did not retain the creation date without a deadline: {new_line!r}")
    check("📅" not in new_line,
          f"add_todo invented a deadline when none was supplied: {new_line!r}")
    # new line must stay inside the callout, before the next section
    evidence = StatusNote(out, AREAS).review_evidence()
    check("신규 작업" in evidence.todo_excerpt,
          "new todo escaped the 할 일 section")

# ── add-todo ignores callout examples in plain task sections ─────────────────
with tempfile.TemporaryDirectory() as d:
    vault = Path(d).resolve()
    f = vault / "10_Areas" / "n.md"
    f.parent.mkdir()
    for example in ("<!--\n> [!todo]\n-->\n", "```md\n> [!todo]\n```\n"):
        f.write_text(
            f"---\nstatus: open\n---\n\n## 할 일\n\n{example}- [ ] 기존\n\n## 처리 결과\n",
            encoding="utf-8",
        )
        with patch.object(apply, "VAULT", vault), redirect_stdout(StringIO()):
            rc = apply.main(["apply.py", "add-todo", "10_Areas/n.md", "신규 작업"])
        lines = f.read_text(encoding="utf-8").splitlines()
        check(rc == 0 and any(line.startswith("- [ ] 신규 작업 ➕ ") for line in lines),
              f"hidden callout changed plain task insertion: {example!r}")

# ── apply.add_todo keeps an explicitly supplied weekend deadline ─────────────
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "weekend.md"
    f.write_text(
        "---\ntype: work\nstatus: open\n---\n"
        "# T\n\n## 할 일\n\n- [ ] 기존\n\n## 처리 결과\n\n- \n",
        encoding="utf-8",
    )
    ok, msg = apply.add_todo(f, "주말 마감", "2026-09-12")
    out = f.read_text(encoding="utf-8")
    check(ok, f"add_todo with explicit due failed: {msg}")
    due_line = next((line for line in out.splitlines() if "주말 마감" in line), "")
    check("➕ " in due_line and "📅 2026-09-12" in due_line,
          f"explicit due was not preserved: {due_line!r}")

# ── legacy incident: context in 발생일 / 사용자, tasks + results in 처리 방안 ──
with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    folder = root / CHANGES.folder / "incident"
    folder.mkdir(parents=True)
    tasks_only = folder / "tasks-only.md"
    tasks_only.write_text(
        "---\nstatus: open\n---\n"
        "## 발생일 / 사용자\n\n- 2026-04-27\n\n"
        "## 처리 방안\n\n- [x] 뷰 조건 확인\n- [x] 원인 파악\n\t회신 대기 중\n\n"
        "## 오류 구분\n\n- 논리 오류\n",
        encoding="utf-8",
    )
    with_result = folder / "with-result.md"
    with_result.write_text(
        "---\nstatus: open\n---\n"
        "## 🛠 오류 발생일 / 🙋 사용자\n\n- 2024-01-11\n\n"
        "## ✔ 처리 방안\n\n- [x] 조건절 수정\n\t- YEAR, HAKGI 조건 추가\n\n- 조건절 추가 후 정상 조회 확인\n",
        encoding="utf-8",
    )
    bundle = root / "review.jsonl"
    stdout = StringIO()
    with patch.multiple(scan, VAULT=root, BUNDLE_PATH=bundle), redirect_stdout(stdout):
        scan.main()
    output = json.loads(stdout.getvalue())
    rel = lambda p: str(p.relative_to(root))
    check(output["review"] == [{"path": rel(tasks_only), "result_filled": False}],
          f"legacy incident with only tasks must be reviewed, not filled: {output}")
    check(output["auto_close"] == [{"path": rel(with_result)}],
          f"legacy incident with done tasks and a result must auto-close: {output}")
    rows = ([json.loads(line) for line in bundle.read_text(encoding="utf-8").splitlines()]
            if bundle.exists() else [])
    check(len(rows) == 1 and rows[0]["status_excerpt"] == "- 2026-04-27",
          f"legacy context missing from review bundle: {rows}")
    check(len(rows) == 1 and rows[0]["todo_excerpt"] == "- [x] 뷰 조건 확인\n- [x] 원인 파악\n\t회신 대기 중",
          f"legacy tasks missing from review bundle: {rows}")

    legacy_text = tasks_only.read_text(encoding="utf-8")
    ok, _ = apply.add_todo(tasks_only, "재확인", None)
    check(not ok and tasks_only.read_text(encoding="utf-8") == legacy_text,
          "add_todo wrote a task into a legacy 처리 방안 section")

legacy_open = classify_body("## 처리 방안\n\n- [ ] 원인 파악\n", CHANGES)
check(legacy_open["todo_open"] == 1 and legacy_open["bucket"] == "keep_open",
      f"open task in legacy 처리 방안 not counted: {legacy_open}")

emoji_todo = classify_body("## ✅ 할 일\n\n- [ ] 남은 작업\n\n## 🛠 해결 방안\n\n- [x] 반영\n\n"
                           "## 처리 결과\n\n- 반영\n")
check(emoji_todo["todo_open"] == 1 and emoji_todo["bucket"] == "keep_open",
      f"open task under an emoji-prefixed 할 일 not counted: {emoji_todo}")
alias_only = classify_body("## 🛠 해결 방안\n\n- [ ] 운영 검증\n\n## 처리 결과\n\n- 반영\n")
check(alias_only["todo_open"] == 1 and alias_only["bucket"] == "keep_open",
      f"open task under 10_Areas 해결 방안 not counted: {alias_only}")
both = StatusNote("## 할 일\n\n- [x] 반영\n\n## 해결 방안\n\n- [ ] 운영 검증\n", AREAS)
both_evidence = both.review_evidence()
check(both_evidence.todo_open == 1 and both_evidence.todo_done == 1
      and both_evidence.todo_excerpt == "- [x] 반영\n\n- [ ] 운영 검증",
      f"해결 방안 beside 할 일 not read as tasks: {both_evidence}")

with tempfile.TemporaryDirectory() as d:
    vault = Path(d).resolve()
    f = vault / "10_Areas" / "alias.md"
    f.parent.mkdir()
    alias_text = ("---\nstatus: open\n---\n\n## 🛠 해결 방안\n\n- [ ] 운영 검증\n\n"
                  "## 처리 결과\n\n- 반영\n")
    f.write_text(alias_text, encoding="utf-8")
    with patch.object(apply, "VAULT", vault), redirect_stdout(StringIO()):
        close_rc = apply.main(["apply.py", "close", "10_Areas/alias.md"])
        todo_rc = apply.main(["apply.py", "add-todo", "10_Areas/alias.md", "재확인"])
    check(close_rc == 1 and todo_rc == 1 and f.read_text(encoding="utf-8") == alias_text,
          "apply changed a note whose open task sits under 해결 방안")

# ── every shipped template keeps its required headings ─────────────────────
REQUIRED = {
    "_업무사안.md": ["## 현황", "## 할 일", "## 처리 결과"],
    "_개선.md": ["## 수정 사유", "## 할 일", "## 처리 결과"],
    "_인시던트.md": ["## 발생 정보", "## 프로시저", "## 메뉴 위치",
                   "## 오류 구분", "## 할 일", "## 처리 결과"],
    "_교육.md": ["## 핵심 내용", "## 핵심 정리"],
    "_프로젝트.md": ["## 목표", "## 범위"],
    "_루틴.md": ["## 절차", "## 작업 이력"],
}
for fname, heads in REQUIRED.items():
    p = TEMPLATES / fname
    check(p.exists(), f"missing template {fname}")
    if not p.exists():
        continue
    txt = p.read_text(encoding="utf-8")
    check("![[" not in txt, f"{fname}: forbidden ![[embed]] present")
    fm = re.match(r"^---\s*\n(.*?)\n---", txt, re.DOTALL)
    check(bool(fm), f"{fname}: no frontmatter")
    if fm:
        sm = re.search(r"^status:\s*(\S+)", fm.group(1), re.MULTILINE)
        check(bool(sm) and sm.group(1) in
              {"open", "in-progress", "hold", "closed", "active"},
              f"{fname}: status not enum-valid")
    for h in heads:
        check(re.search(rf"^{re.escape(h)}\s*$", txt, re.MULTILINE) is not None,
              f"{fname}: missing heading {h!r}")

if FAILURES:
    print(f"FAIL ({len(FAILURES)})")
    for x in FAILURES:
        print("  -", x)
    sys.exit(1)
print("OK — status-sync contract holds for legacy + callout templates")
