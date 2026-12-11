# Changelog

## Unreleased

- [done] [HARNESS] Cut vault lookup cost: `.ignore` for ripgrep, `catalog.py` note catalog, `todo.py` task lookup, monthly `_Wiki/log.md` rotation, index Sources split, slimmer AGENTS.md, summary-callout check (2026-12-11) → docs/runbook.md, docs/enforcement.md
- [done] [HARNESS] Flag missing `references/` and `scripts/` paths in skill docs (2026-12-10) → docs/enforcement.md
- [done] [FEAT] Keep yearless official-document references out of related-note matches (#47) (2026-12-03) → docs/conventions.md
- [done] [HARNESS] Pilot concise notes and related-note candidates (2026-12-03) → docs/conventions.md
- [done] [PLAN] Move the work queue from backlog.md to GitHub issues (#48–#55); file the vault path-classifier architecture work as #56–#58 (2026-12-03)
- [done] [FEAT] Define external deadlines, scheduled dates, and task start dates (2026-12-03) → docs/conventions.md
- [done] [HARNESS] Resolve HWPX tools from agent-home skill installs (2026-12-03)
- [done] weekly-report-compile step 6: register the draft in the weekly meeting Google Sheet after approval (2026-11-30)
- [done] Consolidate per-edit PostToolUse hooks into one runner; markdownlint runs from a local install (2026-11-26) → docs/enforcement.md
- [done] Unified 14_Changes note naming (date·system·screen_id·summary) with system/screen_id/date properties; 356 notes renamed (2026-11-21) → docs/conventions.md
- [done] inbox-process defaults to full scope without asking; appended request text processed as inline items (2026-11-17)
- [done] collect_active_notes encoding debt closed: 0 non-UTF-8 notes in 617 scanned, fail-loud kept (2026-11-14)
- [done] Single harness test runner (`.claude/lib/run_tests.py`) wired into GitHub Actions; `99_Template/` tracked for the status-sync contract test (2026-10-24)
- [done] Public history scrub: filter-repo rewrite of all refs removed real committee/staff names, extension number, org/project names and hwpx `Preview/` thumbnails; verified 0 name hits on all branches (2026-10-23, `main` 4094a21). Follow-ups (GitHub purge, peer reset, backup delete) stay in backlog.md
- [done] Share NFC filename lookup across round_setup generate, verify and bundle (2026-10-24)
- [done] PR #33 follow-ups: NFC round verify, shared hwpx scripts lookup, managed-only homepage link check, BOM/UTF-16 lint baselines + --output (2026-10-24)
- [done] gwaeop-round-manage skill: round scripts/forms moved out of gwaeop-simui-review; forms pseudonymized (blank Preview/, `{{기관명}}` token via `_round.json` `institution`) (2026-10-19)
- [done] Serialize homepage sync and exclude CRLF generated views from weekly reports (2026-10-15)
- [done] Keep unfinished development eligible for weekly change reports (2026-10-10)
- [done] Backfill local change-note business tag (2026-10-10) → docs/change-note-backfill-2026-10.md
- [done] Backfill local work-note tags and required anchors (2026-10-10) → docs/work-note-backfill-2026-10.md
- [done] Support Codex HWPX discovery and lint regression baselines (2026-10-10)
- [done] Skill trigger cleanup, reference extraction, exclusion regressions and seven canonical skill renames (2026-10-10) → docs/design/skill-review-2026-10.md
- [done] inbox: action copy-identity delete gate, shared .claude/lib/hwpx_text.py, evaluator/policy SSOT doc sync (2026-10-07) → docs/design/inbox-eval-rule-conflicts.md
- [done] gwaeop-simui round_setup bundle --src reads parts from a generate --out folder (2026-10-07)
- [done] gwaeop-simui extract_bundle reads legacy .xls via xlrd (2026-10-03)
- [done] note-evaluator defaults to source fact-check table; 5-axis scoring only on full-quality (2026-10-03)
- [done] SessionStart 훅으로 Syncthing 머신 간 커밋 이력 갈라짐 방지 — 뒤처짐만이면 `reset --mixed` 자동 정렬 (2026-09-15) → docs/enforcement.md

- [done] Inbox reference 원본 삭제를 durable copy·wikilink 검증 통과분으로 제한 (2026-09-09) → docs/design/inbox-eval-rule-conflicts.md
- [done] 심의 서식 제외를 Check 2b·4·5가 공유하고 `_교육.md`의 `- #업무/` 제거 (2026-08-02) → docs/enforcement.md
- [done] 태그·앵커 규칙을 실측 관행에 정렬 — 과업심의 Check 4 제외, `20_Training` Check 5 제외, `#부서/` 선택 필드 강등 (2026-08-02) → docs/enforcement.md
