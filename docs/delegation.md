# Delegation

The orchestrator plans, routes, and verifies. Heavy work goes to sub-agents.

## Routing Table

### Mandatory Gates (blocking)

If any trigger applies, delegate first — do not proceed without it.

| Trigger | Delegate to | Context to pass |
|---------|------------|----------------|
| Error log present (PARAMETER_INFO, ERR_INFO, stack trace) | `incident-analyst` | Full error log, menu path, date/time |
| Improvement/change plan requested | `improvement-planner` | Change description, related menu/procedure |
| File to process in `01_Inbox/` (action or reference) | `inbox-process` skill | File path or subfolder (`action/`/`reference/`) |
| Tag 검증 | **1차 `.claude/lib/validate_tag.py --json`** (결정론적). 스크립트가 못 푸는 문맥 의존 건만 `tag-validator` | Note content, mode: `suggest` or `validate` |
| Standalone template creation, opening a note, or managing properties | `obsidian-operator` | Template name, save path, initial content |
| 기존 노트 소규모 수정 (수 줄·1~2파일) | **직접 Edit — 위임 금지** (AGENTS.md 위임 비용 규칙 #3) | — |
| Training note cleanup requested | `training-note-manager` | Training info, note path |

A specialist assigned to produce a note owns its file through completion and returns its final path to the main thread for verification. Use `obsidian-operator` for standalone app operations and workflows that explicitly assign it the write, such as MOC creation.

### Background Gates (non-blocking)

| Trigger | Delegate to | Context to pass |
|---------|------------|----------------|
| Past cases / similar notes needed | `vault-navigator` | Keywords, work domain |
| Periodic vault cleanup | `vault-clean` skill | — |
| 프로젝트 허브 120줄 초과 또는 프로젝트 폴더 정리 요청 | `project-restructure` skill | 프로젝트 폴더 경로 |
| Weekly system change report needed | `change-log-compile` skill | Date range (default: past week) |
| 2026 홈페이지 사업 진행 정보 수집·갱신 | `homepage-collect` skill | Vault path; existing `.env`; newknue boards and 14-site config; note-producing sync runs via `obsidian-operator` |
| 이번 주/다음 주 진행·예정 주간업무회의 자료 요청 | `weekly-report-compile` skill | 1주/2주 범위 (직전주 실적 집계는 `change-log-compile`가 먼저) |
| 과업심의 요청 검토 (위원 관점 지적·판정) | `gwaeop-simui-review` skill | 심의요청서·제안요청서·산출내역서 경로 + 회차 폴더 |
| 과업심의 회차 운영 (셋팅·서류 생성·통합본·결과 기입·붙임) | `gwaeop-round-manage` skill | 회차 폴더 + `_round.json` |
| Status open→closed sync needed | `status-sync` skill | — |
| Syncthing conflict files present | `syncthing-conflict-resolve` skill | — |
| `.hwpx` 문서 작업 | `hwpx` skill | File path, operation type |
| 대외 발신 문서 초안(공문·회신·안내·업무 메일) | `knue-gongmun-draft` skill | 근거 노트·원문 경로 |
| 납품 산출물 검수 + 수행사 보완요구 메일 | `deliverable-review` skill | 산출물 폴더 + 과업지시서·계약서 경로 |
| 개조식 보고서(계획(안)·추진·검토·결과 보고) 작성·수정 | `knue-report-draft` skill | 프로젝트 폴더 또는 원본 hwpx 경로 |
| Note created by agent (모든 생성 경로) | **메인 스레드가** 게이트 실행: 1차는 기계 검사(`check-template.py`·`validate-tags.sh`·`moc_gate.py`) + 훅이 못 잡는 잔여분 직접 확인(area 적합성·MOC 순방향 등록·**`10_Areas` 업무사안 외 노트 종류의 섹션 구조** — `20_Training/`의 `#업무/` 부재는 위반 아님), `note-evaluator`는 **조건 해당 시에만** 기본 모드(원본 대조 사실검증)로 호출 (조건 목록 → `inbox-process/SKILL.md` 5단계-3-b). `full-quality`를 명시해 부를 때는 `check-template.py`·`validate-tags.sh`·`moc_gate.py` 실행 결과(템플릿·태그 경고 여부와 해당 도메인의 MOC 판정)을 프롬프트에 넣는다 — 평가자는 훅을 재실행하지 않는다. 생성자는 자기 노트를 평가하지 않는다 (AGENTS.md 위임 비용 규칙 #5) | note path, 워커가 반환한 추출본 경로 |

### Escalation

| Trigger | Action |
|---------|--------|
| Same error repeats 2+ times | Report to user and stop |
| Existing note modification appears necessary | Confirm with user (Golden Principle #1) |
| Unknown tag needed | Request user approval for new tag |

## Agent Context Manifests

### incident-analyst
- Required: PARAMETER_INFO block, ERR_INFO block, stack trace (if present)
- Optional: menu path (`#업무/`), department (`#부서/`), occurrence date/time
- Reference: `docs/architecture.md`, `docs/eval-criteria.md`

### improvement-planner
- Required: improvement description (free-form)
- Optional: related SQL, procedure name, UI menu path
- Reference: `docs/architecture.md`, `docs/conventions.md`, `docs/eval-criteria.md`

### vault-navigator
- Required: search intent (what are you looking for)
- Optional: work domain, date range, folder scope
- Specify thoroughness: `quick` | `medium` | `very thorough`
- Reference: official `obsidian-cli` skill, [Vault Lookup](runbook.md#vault-lookup), `docs/eval-criteria.md`

### tag-validator
- Required: note content or path
- Required: mode — `suggest` (create tags) or `validate` (check existing tags)
- Reference: `.claude/agents/workflows/tag-normalize/WORKFLOW.md`, `docs/eval-criteria.md`

### obsidian-operator
- Required: operation type (`create` | `open` | `append` | `prepend` | `set-property`)
- Required: save path or note name
- Optional: template name, initial frontmatter
- Reference: official `obsidian-cli` skill, [Vault Lookup](runbook.md#vault-lookup), `docs/eval-criteria.md`

### training-note-manager
- Required: training name, date (or note path)
- Optional: content summary, quality evaluation requested
- Reference: `99_Template/_교육.md`, `docs/eval-criteria.md`

## Multi-step Chains

Single-step routing handles most requests. For compound requests, chain agents sequentially — pass previous output as context to the next.

| Request shape | Chain |
|---------------|-------|
| 에러 분석 + "개선 방안도 정리해줘" | `incident-analyst` → `improvement-planner` (pass incident note path) |
| "비슷한 에러 찾고 인시던트 노트 만들어줘" | `vault-navigator` → `incident-analyst` (pass search results) |
| "과거 사례 참고해서 개선안 작성해줘" | `vault-navigator` → `improvement-planner` (pass search results) |
| "정리해서 MOC에 반영해줘" / "synthesis 만들어줘" | `vault-navigator` → `obsidian-operator` (pass note paths) |

Pattern: collect prior agent's output (note path, summary) → inject into next agent's prompt explicitly.

## Delegation Principles

- Pass context as **file paths**, not inline content.
- Sub-agents have no conversation history — include all necessary background in the prompt.
- Structural changes returned by agents (folders, links) → apply in current cycle.
- Behavioral change suggestions returned by agents → confirm with user before applying.

## 위임 비용 규칙 원문

AGENTS.md에는 규칙 문장만 남기고(2026-12-11), 확립 당시의 근거·사고 경위를 담은 원문을 여기 보존한다.

### 원문 (2026-07-24 확립, 2026-08-02·2026-07-30 개정)

1. **서브에이전트는 다른 서브에이전트를 호출할 수 없다 — 단 이건 정의로 강제해야 참이 된다.** 실측 정정(2026-08-02): 에이전트 정의 frontmatter에 `tools:`가 없으면 **`Agent`를 그대로 상속**한다. 이 상태에서 `inbox-reference-worker`가 자기 자신을 자식으로 띄우고 **결과를 기다리지 않고 즉시 반환**해, 메인 스레드가 산출물 0건으로 오판 → 재디스패치 → 두 워커가 같은 배치를 중복 처리했다(228k 토큰 + 중복 노트). 무음 실패가 아니라 **async 위임 후 고아 자식**이 실제 실패 모드다.

   따라서 `.claude/agents/*.md` 전부에 `tools:` 화이트리스트를 명시해 `Agent`·`Task`·`Workflow`를 제외한다(`Bash, Read, Write, Edit, Glob, Grep, Skill, WebFetch, WebSearch, ToolSearch`). 새 에이전트를 추가할 때도 이 줄을 반드시 넣는다 — 빠뜨리면 규칙이 조용히 무효가 된다.

   위임이 꼭 필요하면 **보고에 적어 메인 스레드가 호출**하게 한다. `check-nested-delegation.py` 훅은 **산문 위임 지시만** 잡는 문서 린터다(런타임 Agent 호출은 검사 범위 밖) — 런타임 차단은 위 `tools:` 화이트리스트가 담당한다.
2. **스크립트 우선.** 규칙표 대조·경로 계산·해시 비교처럼 결정론적인 일은 스크립트로 끝내고, **판단이 필요한 잔여분만** 에이전트로 에스컬레이션한다 (status-sync·vault-clean·syncthing-conflict-resolve가 이 패턴).
3. **소규모 편집은 직접.** 수 줄·1~2파일 수정에 풀에이전트 왕복(수만 토큰·수십 초)은 금지. `_Wiki/log.md` 한 줄 append도 직접 Edit.
4. **검증자 ≥ 생성자.** 품질 게이트 에이전트의 모델은 생성자와 같거나 강해야 한다.
5. **품질 게이트는 메인 스레드 책임 — 기계 검사가 1차, `note-evaluator`의 기본 모드는 원본 대조 사실검증** (2026-07-30 개정). 노트 생성 에이전트(`improvement-planner`·`incident-analyst`·`training-note-manager`·`inbox-action-worker`)가 반환하면 메인 스레드가 게이트를 돌린다. 생성자가 스스로 부를 수 없고(규칙 #1), 불러서도 안 된다(self-preference).

   `docs/eval-criteria.md`의 기계 검사 결과와 워커가 반환한 추출 자료를 재사용한다. 기본 평가 출력은 필드·원본 값·노트 값·결과(`PASS`/`FAIL`/`UNVERIFIED`) 표다. 값 불일치는 `FAIL`, 원본 부재는 `UNVERIFIED`로 처리하고 원본 삭제를 허용하지 않는다. 5개 기준 5축 평가는 사용자가 명시적으로 full-quality를 요청한 경우에만 수행한다. `20_Training/`의 `#업무/` 부재는 위반이 아니다.

   호출 조건·스코프 한정은 `inbox-process/SKILL.md` 5단계-3. 호출 시에도 구조·태그 재채점 금지, 원본 재추출 금지(워커가 반환한 추출 경로 재사용).

   FAIL이면 지적 항목을 수정한 뒤 사용자에게 보고한다. `UNVERIFIED`이면 원본 확인 전 삭제를 보류한다.

6. **기준을 쓸 때 "How to test"가 결정론적이면 훅/스크립트로 만든다.** 안 만들면 그 비용은 매 산출물마다 LLM 토큰으로 청구된다 — `eval-criteria.md` Template Adherence가 헤딩 대조 훅 없이 운영돼 노트 1건당 101k를 태운 사례(2026-07-30, `docs/enforcement.md` 승격 로그 #13). 동시에 **기준은 실측 관행과 대조해 쓴다**: 같은 사례에서 LLM 평가자가 템플릿 문자 그대로 채점해 다수 관행(`## 🙋‍♂️ 관련` 116/202건)을 위반으로 오판했다.
