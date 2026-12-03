> **Agent workflow — not a skill.** `incident-analyst` 에이전트가 인시던트 노트 작성 시 Read로 읽는 절차서다.
> Skill 툴로 호출되지 않는다. 소유 에이전트: `.claude/agents/incident-analyst.md`

# Incident Analysis

Analyze 통합학사시스템 errors and produce a structured incident note.

## 워크플로우

### Step 0: 사전 컨텍스트 확인

에러 로그에서 도메인(프로시저명·메뉴코드)을 먼저 추출한 뒤:

1. `ls "_Wiki/topics/{도메인}-운영-MOC.md"` — 기존 운영 MOC 존재 여부 확인
2. MOC가 있으면 `## 반복 인시던트 패턴` 섹션을 참조하여 이미 알려진 유형인지 확인
3. 기존 패턴과 일치하면 이후 분석 단계에서 해당 패턴 우선 참조

### Step 1: 에러 로그 파싱

에러 로그에서 다음 핵심 정보를 추출한다:

| 필드 | 추출 위치 | 예시 |
|------|----------|------|
| 프로시저/서비스 | `serviceName`, `methodName` | `Hl0927Service/save01SinchList` |
| 메뉴 코드 | `mc`, `REQUEST_MENU_CD` | `3020927` |
| 에러 타입 | Exception 클래스명 | `SQLIntegrityConstraintViolationException` |
| 발생 일시 | 로그 타임스탬프 | `2025-06-16 11:16:37` |
| 사용자 정보 | `SESSION_USER_ID`, IP 등 | `310071` |
| 관련 파라미터 | `PARAMETER_INFO` 내 핵심 값 | 학번, 년도, 학기 등 |

파라미터에서 업무 맥락을 파악한다. YEAR, HAKGI, HAKBEON 등은 학사 데이터의 핵심 키이다.

에러 로그가 불완전하면 분석 가능한 부분만 진단하고 누락 정보를 명시한다.

### Step 2: 유사 인시던트 검색

다음 순서로 검색한다 (`**` glob으로 상반기/하반기 하위 폴더 포함):

1. **프로시저명으로 정확 매칭**: `14_Changes/incident/` 하위에서 동일 프로시저명 `rg --no-ignore`
2. **메뉴 코드로 정확 매칭**: 7자리 메뉴 코드로 `rg --no-ignore`
3. **에러 타입 검색**: Exception 클래스명·ORA 코드로 `rg --no-ignore`
4. **Archive 확장**: `90_Archive/` 하위에서 동일 업무 영역 Grep

검색 결과가 있으면 과거 해결 방안을 참조하여 진단에 활용한다.

### Step 3: 근본 원인 진단

에러 타입별 주요 원인·확인 포인트·통합학사시스템 반복 패턴 → `references/error-types.md`

진단은 로그 근거 기반으로 한다. 추측일 경우 "추정"으로 명시한다.

에러 분석 결과 시스템 개선이 필요한 경우, improvement-planner 연계를 제안한다.

### Step 4: 인시던트 노트 생성

#### 경로 + 파일명 (스크립트 위임)

반기 판단, 경로 조합, 파일명 검증·중복 suffix는 모두 `scripts/new_incident_path.py`로 위임한다. LLM은 `system`·`screen_id`·요약만 정한다.

```bash
python3 .claude/agents/workflows/incident-analyze/scripts/new_incident_path.py \
  --date {발생일 YYYY-MM-DD} --system PATIS --screen-id {hl_3020303_u|생략} --summary "{메뉴·기능 + 증상, 45자 이하}"
```

출력 예: `/Users/.../14_Changes/incident/2026/상반기/2026-04-10 PATIS hl_3020303_u 담당교수관리 저장 시 강의교수 PK 중복 오류.md`

스크립트가 하는 일: 발생월 1~6 → `상반기` / 7~12 → `하반기`, `system` 어휘·`screen_id` 형식·요약 길이/금지 문자 검증(위반 시 exit 2), `14_Changes` 안에 같은 이름이 있으면 ` (2)`. 파일은 생성하지 않고 경로만 반환한다.

- `system`: `PATIS`·`sugang`·`webservice`·`uniweb`·`홈페이지`·`공통` 중 하나 (`99_Template/_메타데이터 규칙.md`)
- `screen_id`: 오류가 난 화면 ID(소문자·밑줄). `mc=3020714`처럼 숫자 메뉴코드만 있으면 patis 레포 xfdl 파일명으로 찾는다. 화면이 특정되지 않으면 생략
- 요약: 어느 메뉴·기능에서 무엇이 실패했는지 (`성적입력 저장 시 YEAR NULL 삽입 오류`)

파일명 `{YYYY-MM-DD} {system} {screen_id} {요약}.md`은 **단일 명명규칙으로 mechanical 강제**된다 (`check-folder-rules.py` Rule 4, 규칙 원천 `.claude/lib/change_naming.py`). 옛 형식 `통합학사시스템 오류 처리 {날짜}_{순번}`은 2026-11-21 폐기 — 쓰면 경고. 반드시 위 스크립트 출력 경로를 사용할 것.

#### 중복 방지

동일 프로시저 + 동일 에러 타입 + 동일 날짜의 인시던트가 이미 존재하면 신규 노트를 생성하지 않는다. 기존 노트의 `## 프로시저`와 `## 오류 구분` 섹션을 읽어 비교한다. 중복이면 기존 노트 경로를 보고하고 재발 여부만 사용자에게 확인한다.

#### 노트 구조

`99_Template/_인시던트.md`을 사용한다. 새 노트는 frontmatter 바로 다음 첫 내용 줄에
`<!-- concise-note -->`을 둔다. 작성 전에 frontmatter와 `## 관련` 태그, 확인한 PR·이슈와
공문번호를 담은 초안에서 후보를 찾는다.

```bash
python3 .claude/lib/related_notes.py - --vault . --domain "<도메인>" < "<검색 대상 폴더 밖 초안 파일>"
```

후보의 `reasons`와 본문을 확인하고 직접 관련 있는 노트만
`관련`·`관련 문서`에 합계 최대 세 건 연결한다. 아래 Wiki 피드백에서 확인한 운영 MOC도
이 수에 포함한다. 원본 첨부는 별도로 연결한다.

| 섹션 | 채우는 내용 |
|------|-----------|
| frontmatter | `type: change`, `change_type: incident`, `status: open`, `system`·`screen_id`(있을 때만)·`date`(발생일) — 스크립트에 넘긴 값과 같게 (`note_rules.py` Check 6이 파일명과 대조). (`date created`/`date modified`는 Linter가 자동 관리 -- 직접 넣지 않음). 공문으로 접수된 장애면 `doc_date: YYYY-MM-DD`(공문 시행일), 접수일이 다를 때만 `recv_date` 추가 -- `99_Template/_메타데이터 규칙.md` |
| `인시던트 요약` 콜아웃 | 핵심 한 문장 |
| `#` 제목 | 파일명과 같게 (`{YYYY-MM-DD} {system} {screen_id} {요약}`) |
| `## 관련` | 태그는 **직접 작성** (`validate_tag.py --json`으로 검증. tag-validator 위임 금지 — 서브에이전트는 서브에이전트를 호출할 수 없다). 형식: `#부서/{부서명}/{직급}_{이름}` + `#업무/{영역}/{하위영역}/{메뉴명}` |
| `## 발생 정보` | 발생 일시 (`YYYY-MM-DD HH:mm`) + 기타 맥락 |
| `## 프로시저` | `{ServiceName/methodName}` |
| `## 메뉴 위치` | `{메뉴코드}` (텍스트 경로만; 태그는 `## 관련`으로) |
| `## 오류 구분` | Exception 클래스명 |
| `### PARAMETER_INFO` | 핵심 파라미터만 발췌 (code block) |
| `### ERR_INFO` | 에러 메시지 (code block) |
| `## 관련 문서` | 고른 관련 노트와 첨부 링크. 링크가 없으면 섹션을 생략한다 |
| `## 할 일` | `- [ ] {진단 기반 처리 항목} ➕ {오늘 날짜}`. 명시된 외부 기한만 `📅`, 작업 예정일은 `⏳`, 표시 시작일은 `🛫` (`docs/conventions.md` → Task dates) |
| `## 처리 결과` | 처리 전에는 비운다. 완료 후 결과 한 줄과 관련 PR·이슈 링크를 남기고, 커밋 SHA·브랜치·CI/리뷰 집계는 PR에 둔다 |

**사용자 정보 부족 시**: SESSION_USER_ID만 있고 부서명/사용자명을 특정할 수 없으면 `#부서/` 태그 없이 `## 발생 정보`에 `SESSION_USER_ID: {id}`로 기록한다.

### Step 5: Wiki 피드백

노트 생성 직후 `_Wiki/contracts.md` Wiki Feedback Payload 규칙에 따라 **직접 수행**한다 (Read + Edit). obsidian-operator 위임 금지 — 이 스킬은 서브에이전트(incident-analyst)가 읽으며, **서브에이전트는 다른 서브에이전트를 호출할 수 없다**(도구 목록에 `Agent` 없음). 과거 위임 지시는 실행 불가였다.

1. **log.md append**: `- {오늘날짜} #incident [[{노트 경로}]] — {도메인} 생성`
2. **MOC 확인**: `_Wiki/topics/{도메인}-운영-MOC.md` 존재 여부 점검
   - 존재 → **양방향**: MOC `## 반복 인시던트 패턴`에 wikilink append + 이 노트 `## 관련 문서`에 `- 운영 MOC: [[{도메인}-운영-MOC]]` 역링크 추가 (관련 노트 세 건 한도에 포함, contracts.md MOC 갱신 조건)
   - 없음 → 동일 도메인 인시던트 수 `rg --no-ignore -l "{도메인}" 14_Changes/incident`로 카운트 → 3건+ 이면 "운영 MOC 생성을 권장합니다" 보고

### Step 6: 보고

분석 결과를 요약 보고한다:
- 에러 원인 (1-2줄)
- 유사 과거 사례 유무
- 권장 처리 방안
- 추가 확인이 필요한 사항

---

## 참고 자료

- **`references/error-types.md`** — 에러 타입별 진단 가이드, 통합학사시스템 반복 패턴
