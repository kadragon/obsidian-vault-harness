# AGENTS — Obsidian Vault

Work log vault for 통합학사시스템 administrator. Notes only — no source code.
XML, Java, SQL, and procedure content comes from user-provided materials or existing notes.

## Docs Index

| File | When to read |
|------|-------------|
| `docs/architecture.md` | Deciding which folder a note belongs in |
| `docs/conventions.md` | Writing filenames, tags, frontmatter, **or MOC creation rules** |
| `99_Template/대학 보고서 양식/` (including `부서 공통/`) | When drafting university reports, plans, or requests, consult the matching HWPX template and use a copy as the starting document. If the requesting office supplies a submission form, use that form. |
| `docs/workflows.md` | Processing Inbox, creating incident/improvement notes, **or updating domain MOCs** |
| `docs/delegation.md` | Deciding which agent/skill to use |
| `docs/eval-criteria.md` | Evaluating note quality after creation — all agent context manifests reference this as the evaluation rubric |
| `docs/enforcement.md` | Enforcement layer status and how to strengthen it |
| `docs/harness-log.md` | Harness edits with falsifiable predictions — read before re-auditing or removing a harness asset |
| `docs/design/*.md` | 다중 세션 작업의 승인된 설계 문서를 확인하거나 후속 티켓의 근거를 찾을 때 |
| `docs/runbook.md` | Diagnosing hook failures, checking skill trigger phrases, looking up agent capabilities, **querying the 통합학사 Oracle DB from the vault**, **or placing/naming a new harness asset (skill·agent·workflow·script)** |
| `_Wiki/README.md` | Understanding the wiki layer structure (index·log·MOC·entities·topics·syntheses) |
| `_Wiki/workflow.md` | Cross-skill process flow and search priority — read before vault search or multi-skill chains |
| `_Wiki/contracts.md` | Source note / wiki page / synthesis / **operational MOC** document contracts |
| `_Wiki/index.md` | Vault topic map — starting point for exploring existing wiki pages |
| `_Wiki/log.md` | Append-only ingest/event log (current month; past months in `_Wiki/log/`) — write here after note creation or closure |
| `docs/migration-flat-areas.md` | One-time migration guide for flat `10_Areas/` notes (reference only) |
| `docs/migration-googledrive.md` | Handling `C:\Dev\GoogleDrive` files, or checking what was already ingested into `_Sources/` |

## Golden Principles

1. **Existing notes are immutable by default** — edit an existing note only within a user-authorized scope; a general processing request does not authorize unrelated existing-body edits. The scope may name a note class or domain rather than every file, including `_Sources/` or `_Wiki/` updates. Notes created in the current task may be corrected before handoff.
2. **Follow templates** — new notes must use the matching template from `99_Template/`. Internal note links use plain `[[노트명]]`; `![[...]]` is allowed for file attachments and `.base` files and otherwise requires an explicit request. 기계 판정은 `.claude/lib/note_rules.py` Check 1.
3. **Normalize tags** — `#업무/` and `#부서/` tags follow the `tag-normalize` agent workflow rules. When uncertain, delegate to `tag-validator`. Mechanically enforced via `validate-tags.sh` PostToolUse hook.
4. **Follow folder rules** — no loose `.md` files in `12_Projects/` (folders only); no file creation in `90_Archive/`; `10_Areas/` depth max 2 levels (attachments → `YYYYMM_{summary}/` folder using the full title, inner file `_YYYYMM_{summary}.md` with `_` prefix; no attachments → single `.md` at area root, no wrapper folder). See `docs/conventions.md` → `10_Areas/ Depth Rules`.
5. **Inbox via skill** — all `01_Inbox/` processing (action + reference) must use the `inbox-process` skill. A single clear inline/plaintext item, including one `.txt`/`.md` file, may be executed by the main thread under the same procedures and gates; multi-item work uses the branch workers.

## Workflow Gates

Workflow gate (not a Golden Principle — threshold-based): when a domain reaches 20+ notes or 3+ recurring incident types, create or update `_Wiki/topics/{도메인}-운영-MOC.md` (structure: `_Wiki/contracts.md`); register in `_Wiki/index.md` and `_Wiki/log.md`. Details: `docs/workflows.md` → `moc` workflow.

## Delegation — Quick Reference

Never perform these directly without the designated agent/skill:

| Task | Delegate to (skill → Skill tool · agent → Agent tool) |
|------|------------|
| Error log / incident analysis | `incident-analyst` agent |
| Improvement plan authoring | `improvement-planner` agent |
| Vault search / past cases | `vault-navigator` agent |
| Tag 검증·정규화 | **1차: `.claude/lib/validate_tag.py --json`** (결정론적) · 문맥 의존 건만 `tag-validator` agent |
| 노트 품질 평가 (기본: 원본 대조 사실검증; 명시 요청 시 full-quality 5축) | `note-evaluator` agent |
| `01_Inbox/` document processing (공문·참고자료 모두) | `inbox-process` skill |
| 과업심의 요청 검토 (위원 관점 지적·판정) | `gwaeop-simui-review` skill |
| 과업심의 회차 운영 (셋팅·서류 생성·위원별 통합본·결과 기입·결재상신 붙임) | `gwaeop-round-manage` skill |
| Training note cleanup | `training-note-manager` agent |
| 독립적인 템플릿 노트 생성·열기·프로퍼티·앱 내 JS (전문 워커가 맡은 노트는 해당 워커가 완성) | `obsidian-operator` agent |
| 기존 노트 본문 **소규모 수정**(수 줄·1~2파일) | 직접 Edit — 위임 금지 (§Delegation 비용 규칙) |
| Vault cleanup (Archive) | `vault-clean` skill |
| 길어진 `12_Projects/` 허브 노트 단계별 분리·프로젝트 폴더 정리 | `project-restructure` skill |
| Status open→closed sync | `status-sync` skill |
| Syncthing conflict files | `syncthing-conflict-resolve` skill |
| `.hwpx` 문서 생성/읽기/편집 | `hwpx` skill |
| 대외 발신 문서 초안(공문·회신·안내·업무 메일) | `knue-gongmun-draft` skill |
| 개조식 보고서(계획(안)·추진·검토·결과 보고) 작성·수정 | `knue-report-draft` skill |
| 납품 산출물 검수 + 수행사 보완요구 메일 | `deliverable-review` skill |
| 주간업무회의 자료 생성 | `weekly-report-compile` skill |
| 시스템 변경 이력 주간 보고서 생성 | `change-log-compile` skill |
| Domain MOC 사전 조사 | `vault-navigator` agent |
| Domain MOC 노트 생성·등록 | `obsidian-operator` agent |

Full context manifest → `docs/delegation.md`

### 위임 비용 규칙

1. **서브에이전트는 다른 서브에이전트를 호출하지 않는다.** `.claude/agents/*.md` 전부에 `tools:` 화이트리스트(`Bash, Read, Write, Edit, Glob, Grep, Skill, WebFetch, WebSearch, ToolSearch`)를 명시해 `Agent`·`Task`·`Workflow`를 뺀다. 새 에이전트도 이 줄이 없으면 규칙이 무효가 된다. 위임이 필요하면 보고에 적어 메인 스레드가 호출한다.
2. **스크립트 우선.** 결정론적인 일은 스크립트로 끝내고 판단이 필요한 잔여분만 에이전트로 올린다.
3. **소규모 편집은 직접.** 수 줄·1~2파일 수정은 위임하지 않는다. `_Wiki/log.md` 한 줄 append도 직접 Edit.
4. **검증자 ≥ 생성자.** 품질 게이트 에이전트의 모델은 생성자와 같거나 강해야 한다.
5. **품질 게이트는 메인 스레드 책임.** 노트 생성 에이전트(`improvement-planner`·`incident-analyst`·`training-note-manager`·`inbox-action-worker`)가 반환하면 메인 스레드가 기계 검사를 1차로 돌리고, `note-evaluator`는 기본 모드(원본 대조 사실검증, 필드별 `PASS`/`FAIL`/`UNVERIFIED` 표)로 부른다. 5축 평가는 사용자가 full-quality를 명시할 때만. 호출 조건·스코프는 `inbox-process/SKILL.md` 5단계-3. `FAIL`은 고친 뒤 보고하고, `UNVERIFIED`면 원본 삭제를 보류한다. `20_Training/`의 `#업무/` 부재는 위반이 아니다.
6. **결정론적 기준은 훅·스크립트로 만들고, 기준은 실측 관행과 대조해 쓴다.**

근거와 사고 경위: `docs/delegation.md` → 위임 비용 규칙 원문.

## Search Priority

Find candidates from metadata, then read only what you picked ([Vault Lookup runbook](docs/runbook.md#vault-lookup)):

1. `python3 .claude/lib/catalog.py search <terms>` — path · type · status · tags · one-line summary per note.
2. `python3 .claude/lib/todo.py` for open tasks and deadlines (do not read `_Wiki/대시보드.md`).
3. Grep/Glob for body text — `.ignore` makes notes searchable without `--no-ignore`; Obsidian CLI for backlinks and properties when the app is open.
4. `_Wiki/index.md` and domain MOCs for topic context. Never read `_Wiki/log.md` or a long hub note whole — grep headings, then read the section.

Delegate to `vault-navigator` when scope is unclear or spans many areas.

## Branching

Direct-to-main: allowed — notes-only vault; no feature branches required.

<!-- commit-guard: allow-main -->

## Context Management

- Write `handoff-{feature}.md` at the **start** of long tasks, not when context is already full.
- **Deliberate override of the platform default:** when context overflows, prefer **reset** over
  compaction/summarization. Vault work is note-at-a-time; a summarized transcript loses the exact
  note paths and frontmatter values a resumed task needs, so a clean session + `handoff-` note
  beats a compacted one here.
- Use this file as the entry point; load `docs/` files only on demand.

## Hard Stops — Always ask the user

Global `~/.claude/CLAUDE.md` §Hard stops governs ambiguity/irreversibility. Vault-specific additions:

- Same error repeats 2+ times.
- Modifying any existing note outside the user-authorized scope appears necessary.

## Maintenance

Update this file only when the global bloat test (`~/.claude/CLAUDE.md` §Core principles) says the
rule belongs in an always-loaded file — i.e. removing it would cause a mistake, and it is not
discoverable from code / config / docs.

**Never add:** architecture summaries, directory overviews, style conventions enforced by tooling, anything visible in the repo, temporary or task-specific instructions.
