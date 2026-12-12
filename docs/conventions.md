# Conventions

## File Naming

| Note type | Pattern | Example |
|-----------|---------|---------|
| Incident | `{발생일} {system} {screen_id} {오류 요약}` — screen_id는 있을 때만 (generator: `incident-analyze` 워크플로우의 `new_incident_path.py`) | `2026-04-10 PATIS hl_3020303_u 담당교수관리 저장 시 강의교수 PK 중복 오류` |
| Improvement | `{완료일} {system} {screen_id} {변경 요약}` (generator: `improvement-plan` 워크플로우의 `new_improvement_path.py`) | `2026-10-23 홈페이지 게시글 대표 URL canonical 적용` |
| Work matter | `YYYYMM_{summary}` | `202604_학점교류 신청서류 간소화` |
| Training | `YYYY-MM-DD {name}` | `2026-04-10 정보보안 교육` |
| Project | `{identifier}` (folder name) | `2026_과업심의_API분리` |

### `14_Changes/` Naming (2026-11-21)

- 규칙 원천: `.claude/lib/change_naming.py` — 생성 스크립트·`check-folder-rules.py` Rule 4·`note_rules.py` Check 6이 같은 모듈을 쓴다.
- `system` 어휘: `PATIS` · `sugang` · `webservice` · `uniweb` · `홈페이지` · `공통`. `screen_id`는 소문자·밑줄(`hl_3020701_u`).
- 요약은 40자 안팎(상한 45자). `\ / : * ? " < > | # ^ [ ]`와 `—`는 쓰지 않는다 — 긴 부연은 본문 요약 callout에 둔다.
- 폴더는 `{incident|improvement}/{YYYY}/{상반기|하반기}/`(2023년분은 월 폴더 유지). 첨부가 있으면 `{이름}/_{이름}.md`.
- frontmatter `system`·`screen_id`·`date`를 파일명과 같게 둔다. 같은 이름이 있으면 ` (2)`.

### `10_Areas/` Depth Rules

- **Max 2 levels**: `10_Areas/{area}/` — notes live here, never deeper.
- **No attachments → single `.md`** at area root. Do not create a wrapper folder.
- **With attachments → folder per note**: folder name `YYYYMM_{summary}` (full title, not shortened). The note inside uses the same slug with a `_` prefix: `_YYYYMM_{summary}.md`.
- No fixed length cap on `{summary}` — match the source document's title. Long, fully descriptive Korean titles are the vault norm (generator: `inbox-process` 스킬 `new_work_path.py`).

```text
10_Areas/수업성적/
  202606_강의평가 삭제 요청.md                ← no attachments → single file
  202605_수업시간표 삭제 요청/                 ← has attachments → folder (full title)
    _202605_수업시간표 삭제 요청.md
    수업시간표삭제요청_채지아.txt
```

## Frontmatter

All notes follow the template frontmatter:

```yaml
---
type: work | change | project | training | routine | reference
status: open | in-progress | hold | closed | active   # closed = terminal (status-sync 스킬이 기록). 'done'/'resolved'는 비표준 — 사용 금지
change_type: incident | improvement   # only when type: change
doc_date: YYYY-MM-DD                  # 선택 — 공문 시행일 (공문 유래 노트만)
recv_date: YYYY-MM-DD                 # 선택 — 접수일, doc_date와 다를 때만
---
```

`doc_date`는 **`#` 제목의 날짜 프리픽스를 대체한다** (2026-07-30). 제목엔 날짜를 붙이지 않는다 — 폐기 근거·전체 필드 규칙은 SSOT인 `99_Template/_메타데이터 규칙.md`. 형식(`YYYY-MM-DD`)은 `check-template.py` Check 2c가 검사한다.

## Task dates

Use `➕ YYYY-MM-DD` for the date a task was added and `✅ YYYY-MM-DD` when it is completed.

- `📅 YYYY-MM-DD` (due) records an explicit external deadline, such as an official
  submission, reply, procurement review, or budget deadline. Preserve the given
  date even if it falls on a weekend.
- `⏳ YYYY-MM-DD` (scheduled) records the day you plan to work on the task.
- `🛫 YYYY-MM-DD` (start) records the earliest day the task should surface for work.

Add these three dates only when the corresponding date is known. The date hook
validates the format and calendar date. The dashboard counts overdue tasks by
their `📅` date. Without `🛫`, deadlines appear in the preview seven weekdays
before the deadline and become active three weekdays before it (Monday through
Friday, including public holidays). An earlier `⏳` can activate work sooner.
An explicit `🛫` overrides both windows and `⏳`, but never hides a due or
overdue task. Active tasks stay visible until completed or cancelled.

## Tag System

### `#업무/` tags
- Classify work function / menu.
- Hierarchy: `#업무/{대분류}/{소분류}` — e.g. `#업무/수강신청`, `#업무/학적/생성`
- Detailed rules → `.claude/agents/workflows/tag-normalize/WORKFLOW.md`

### `#부서/` tags
- **Optional field** (demoted 2026-08-02) — absence is not a violation and is not scored. Measured non-holding 56/201 (28%), so requiring it would false-positive. When present, `validate-tags.sh` checks its form.
- Identify requesting or related department.
- Hierarchy: `#부서/{단과대학}/{학과}` or `#부서/{부서명}` — e.g. `#부서/교무처`, `#부서/공과대학`
- When uncertain, delegate to `tag-validator` agent

### Tag authoring rules
- Always check the `tag-normalize` workflow rules before writing tags on a new note.
- Never create a tag that doesn't exist without confirmation from `tag-validator` first.
- Review unresolved manual-check items in `plan.md` periodically.

## Wiki MOC (운영 도메인 허브)

`10_Areas`·`14_Changes` 노트가 누적되면 패턴이 생긴다. 패턴이 생기면 `_Wiki/topics/`에 도메인 MOC를 만들거나 갱신한다.

**언제 만드는가:**

| 조건 | 액션 |
|------|------|
| 동일 인시던트 유형 3회 이상 반복 | 도메인 MOC 반복 패턴 섹션에 추가/갱신 |
| 도메인 노트 20건 이상 누적 | 해당 도메인 MOC 신규 생성 |
| 시즌 사이클이 뚜렷한 도메인 | 캘린더 섹션 추가 |

**파일명:** `_Wiki/topics/{도메인}-운영-MOC.md`
예: `수업성적-운영-MOC.md`, `졸업-운영-MOC.md`, `예산관리-운영-MOC.md`

**표준 구조 (정적 + 라이브 하이브리드):** `_Wiki/contracts.md` → Operational MOC 섹션 참조.

**현재 생성된 MOC:**

Operational MOC (라이브 대시보드 포함):
- [[_Wiki/topics/수업성적-운영-MOC]]: 수업성적
- [[_Wiki/topics/장학-운영-MOC]]: 장학
- [[_Wiki/topics/시설물이용-운영-MOC]]: 시설물이용
- [[_Wiki/topics/교육연구학생지도-운영-MOC]]: 교육연구학생지도
- [[_Wiki/topics/전임교원공채-운영-MOC]]: 전임교원공채
- [[_Wiki/topics/개발공통-운영-MOC]]: 개발공통
- [[_Wiki/topics/졸업-운영-MOC]]: 졸업
- [[_Wiki/topics/예산관리-운영-MOC]]: 예산관리
- [[_Wiki/topics/교직-운영-MOC]]: 교직

Topic MOC (정적 자료 인덱스, `_Wiki/topics/`):
- [[_Wiki/topics/규정-MOC]]: 규정·지침·법령
- [[_Wiki/topics/업무계획-MOC]]: 업무계획·국정과제
- [[_Wiki/topics/홈페이지-MOC]]: 홈페이지 운영·가이드라인
- [[_Wiki/topics/KORUS-MOC]]: 차세대 국립대 자원관리
- [[_Wiki/topics/교무회의-MOC]]: 교무회의 안건 인덱스
- [[_Wiki/topics/기타-MOC]]: 인재개발·계약·보도자료

## Templates

Always pick from `99_Template/` when creating a new note:

| Purpose | Template file |
|---------|--------------|
| Incident | `99_Template/_인시던트.md` |
| Improvement | `99_Template/_개선.md` |
| Work matter | `99_Template/_업무사안.md` |
| Training | `99_Template/_교육.md` |
| Routine | `99_Template/_루틴.md` |
| Project | `99_Template/_프로젝트.md` |
| Metadata rules | `99_Template/_메타데이터 규칙.md` |

> Removed (2026-05): `_업무노트.md` (daily), `_주간노트.md` (weekly) — archived in `90_Archive/daily-note/`

**Content-conditional sections:** `## 관련 문서`는 실제 관련 문서(첨부·설계 문서·위키 등)가 있을 때만 채운다. 없으면 섹션(헤딩+콜아웃) 전체를 생략한다 — `- [[ ]]` 같은 빈 wikilink 플레이스홀더를 남기지 않는다. 템플릿의 모든 섹션을 기계적으로 다 채우는 것이 아니라, 실제 내용 없는 섹션은 생략 가능하다는 원칙. 평가 기준은 `docs/eval-criteria.md` → Template Adherence.

### Concise work and change notes

`_업무사안.md`, `_개선.md`, `_인시던트.md`로 새 노트를 만들 때는 frontmatter 다음 첫 줄의
`<!-- concise-note -->` 표식을 유지한다. 기존 PostToolUse 검사기는 이 표식이 있는 업무사안
본체와 개선·인시던트 노트에만 다음 기준을 경고한다.

- 요약 콜아웃에 현재 상태나 변경 핵심을 한 문장으로 적는다.
- `현황`과 `수정 사유`는 각 섹션에 최대 세 불릿을 쓴다. 한 줄에 사실 하나만 적는다.
- `처리 결과`는 확인된 결과를 한 줄로 적고 관련 PR·이슈 링크를 붙인다. 커밋 SHA, 브랜치,
  CI 통과 내역과 리뷰 집계는 PR에 둔다. 처리 전에는 결과를 비워 둘 수 있다.

작성 전 `python3 .claude/lib/related_notes.py - --vault . --domain "<도메인>"`에
frontmatter와 태그, 공문번호와 PR·이슈 등 확인된 근거를 담은 초안을 표준 입력으로 넘긴다.
초안 파일은 후보를 검색하는 폴더 밖에 둔다.
기존 파일로 확인할 때는 `-` 자리에 파일 경로를 넘긴다. JSON의 `reasons`와 후보 본문을
확인한 뒤, 직접 관련 있는 `link`만 `관련`·`관련 문서` 합계 최대 세 개를 추가한다.
운영 MOC도 이 수에 포함한다. 원본 첨부 링크는 그대로 기록한다.

후보는 `10_Areas/`, `12_Projects/`, `14_Changes/`의 업무·프로젝트·변경 노트와
`_Wiki/topics/`의 운영 MOC에서 찾는다. 화면 ID·저장소가 붙은 PR/이슈 번호·공문번호를
우선하며, 번호만 있는 PR/이슈는 시스템과 도메인도 같은 경우에만 일치로 본다.
점수가 같으면 날짜가 최근인 노트부터 제시한다. 공문번호는 양쪽에 동일한 번호와 연도가 있을 때만 일치로 본다.
연도는 번호에 붙인 시행일(`부서명-1234(2026. 3. 12.)`)이나 대상 번호를 하나로 좁힐 수 있는
`doc_date`에서 읽는다. 연도가 없는 공문번호는 낮은 신뢰도 후보로도 제시하지 않는다.
같은 노트에서 날짜와 함께 적힌 번호나, 괄호 안에 연도가 있지만 시행일 형식이 아닌 번호
(`부서명-1234(2026. 3. 12.(목))`, 접수일 등)는 다른 문서를 가리키는 번호로 보고 `doc_date` 연도를 쓰지 않는다.
다만 줄이나 표 칸의 첫머리에 놓인 `문서번호`·`공문번호`·`시행번호`·`발신번호`·`생산번호` 라벨 바로 뒤의 번호는
그 노트의 번호로 본다. `관련 공문번호:`처럼 앞에 수식어가 붙은 라벨은 다른 문서를 가리킨다.
라벨을 붙인 노트 번호에 이미 시행일이 있거나, 라벨 없는 번호에 읽을 수 없는 날짜가 붙어 있으면
`doc_date` 연도를 다른 번호에 쓰지 않는다.
부서와 시스템만 같은 후보는 본문에서 연관성을 확인할 수 있을 때만 연결한다.
