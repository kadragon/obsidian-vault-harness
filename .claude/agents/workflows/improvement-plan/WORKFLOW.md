> **Agent workflow — not a skill.** `improvement-planner` 에이전트가 개선 노트 작성 시 Read로 읽는 절차서다.
> Skill 툴로 호출되지 않는다. 소유 에이전트: `.claude/agents/improvement-planner.md`

# Improvement Planning

통합학사시스템 개선 사항을 계획하고 문서화하는 절차.

## 워크플로우

### Step 1: 요구사항 분석

개선 요청에서 다음을 파악한다:

| 항목 | 파악 내용 |
|------|----------|
| 대상 시스템 | 통합학사, KORUS, 홈페이지, 수강신청 등 |
| 변경 유형 | 쿼리 수정, 프로시저 변경, UI 변경, 신규 기능 |
| 영향 범위 | 단일 메뉴, 복수 메뉴, 시스템 전체 |
| 긴급도 | 즉시, 이번 주, 다음 업데이트 (명시 안 되면 "다음 업데이트" 기본) |
| 요청 출처 | ITSM, 구두 요청, 인시던트 후속 조치 (명시 안 되면 생략) |

실제 코드 파일(XML, 프로시저 등)에 접근 불가한 경우: 변경 전 코드 블록에 `-- 실제 파일 확인 필요`를 주석으로 남기고, 요청에서 파악 가능한 범위까지만 작성한다.

### Step 2: 사전 컨텍스트 및 과거 사례 확인

`_Wiki/syntheses/`·`14_Changes/improvement/`·`90_Archive/`에서 관련 과거 사례와 기존 분석을 검색한다.

검색은 `docs/runbook.md` → Vault Lookup을 따른다.
1. `14_Changes`에서 프로시저명 또는 키워드로 관련 개선 사례 검색
2. `_Wiki/index.md`·`_Wiki/syntheses/`에 이미 정리된 유사 분석이 있는지 확인
3. 프로시저명/메뉴코드 정확 매칭 확인

syntheses 에 기존 분석이 있으면 이후 단계에서 해당 내용을 우선 활용한다.

### Step 3: 개선 노트 생성

#### 경로 + 파일명 (스크립트 위임)

반기 판단, 파일명 검증, 동명 파일 suffix 결정은 `scripts/new_improvement_path.py`에 위임한다. LLM은 `system`·`screen_id`·요약만 정한다.

```bash
python3 .claude/agents/workflows/improvement-plan/scripts/new_improvement_path.py \
  --date 2026-01-17 --system sugang --summary "NetFUNNEL 거절 시 serviceID·actionID 로그 저장"
# → /Users/.../14_Changes/improvement/2026/상반기/2026-01-17 sugang NetFUNNEL 거절 시 serviceID·actionID 로그 저장.md
```

스크립트가 하는 일: `--date`(작업 완료일, 생략 시 오늘)의 월 1~6 → `상반기` / 7~12 → `하반기`, `system` 어휘·`screen_id` 형식·요약 길이(45자)/금지 문자 검증(위반 시 exit 2), `14_Changes` 안에 같은 이름이 있으면 ` (2)`. 파일명 규칙: `{완료일} {system} {screen_id} {무엇이 어떻게 바뀌었는지}` — screen_id는 노트가 화면 하나를 다룰 때만 (`docs/conventions.md` → `14_Changes/` Naming).

#### 노트 구조

`99_Template/_개선.md`을 사용한다. 새 노트는 frontmatter 바로 다음 첫 내용 줄에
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
| frontmatter | `type: change`, `change_type: improvement`, `status: open`, `system`·`screen_id`(있을 때만)·`date`(완료일) — 스크립트에 넘긴 값과 같게 (`note_rules.py` Check 6이 파일명과 대조). (`date created`/`date modified`는 Linter가 자동 관리 -- 직접 넣지 않음). 공문에서 비롯된 개선이면 `doc_date: YYYY-MM-DD`(공문 시행일), 접수일이 다를 때만 `recv_date` 추가 -- `99_Template/_메타데이터 규칙.md` |
| `개선 요약` 콜아웃 | 핵심 한 문장 |
| `#` 제목 | 파일명과 같게 (`{YYYY-MM-DD} {system} {screen_id} {요약}`) |
| `## 🏷 Todo` | `- [ ] {구체적 작업 항목} ➕ {오늘 날짜}`. 명시된 외부 기한만 `📅`, 작업 예정일은 `⏳`, 표시 시작일은 `🛫` (`docs/conventions.md` → Task dates) |
| `## 📑 메뉴` | `{메뉴코드} / #업무/{영역}/{하위영역}/{메뉴명}` |
| `## 📂 관련 파일` | `{파일명.xml}` 또는 `{프로시저명}` |
| `## 📡 수정 사유` | 불릿 최대 세 개, 한 줄에 사실 하나 |
| `## 관련 문서` | 고른 관련 노트와 첨부 링크. 링크가 없으면 섹션을 생략한다 |
| `## 🛠 주요 코드` | 변경 전/후 코드 (code block) |
| `## 처리 결과` | 처리 전에는 비운다. 완료 후 결과 한 줄과 관련 PR·이슈 링크를 남기고, 커밋 SHA·브랜치·CI/리뷰 집계는 PR에 둔다 |

**주요 코드 작성 시**: 변경 전/후를 `-- 변경 전` / `-- 변경 후` 주석으로 구분한다.

### Step 4: Wiki 피드백

노트 생성 직후 `_Wiki/contracts.md` Wiki Feedback Payload 규칙에 따라 **직접 수행**한다 (Read + Edit). obsidian-operator 위임 금지 — 이 스킬은 서브에이전트(improvement-planner)가 읽으며, **서브에이전트는 다른 서브에이전트를 호출할 수 없다**(도구 목록에 `Agent` 없음). 과거 위임 지시는 실행 불가였다.

1. **log.md append**: `- {오늘날짜} #improvement [[{노트 경로}]] — {도메인} 생성`
2. **MOC 확인**: `_Wiki/topics/{도메인}-운영-MOC.md` 존재 여부 점검
   - 존재 → **양방향**: MOC `## 반복 인시던트 패턴`의 해당 유형에 wikilink **1줄** append (`## 미완료 업무 목록`은 2026-08-03 폐지 — 진행 현황은 라이브 쿼리가 담당) + 이 노트 `## 관련 문서`에 `- 운영 MOC: [[{도메인}-운영-MOC]]` 역링크 추가 (관련 노트 세 건 한도에 포함, contracts.md MOC 갱신 조건)
   - 없음 → Vault Lookup으로 `14_Changes/improvement`에서 동일 도메인 개선 노트를 세고 3건 이상이면 "운영 MOC 생성을 권장합니다" 보고

### Step 5: 업무 태그 지정

태그는 **직접 작성**한다. 후보를 정한 뒤 `python3 .claude/lib/validate_tag.py --json -` 로 검증하고, `valid: false`이면서 `normalized`가 `original`과 다를 때만 그 `normalized` 값을 쓴다. `normalized`가 `original`과 같으면(미등록 area 등 스크립트가 못 고치는 건) 그 태그를 쓰지 말고 문맥 의존 건과 함께 보고에 남겨 메인 스레드가 확정하게 한다. 절차 전문은 `improvement-planner` 정의 §태그 작성.

> tag-validator 위임 금지 — 서브에이전트는 다른 서브에이전트를 호출할 수 없다(도구 목록에 `Agent` 없음).

### Step 6: 보고

생성된 노트 요약:
- 개선 내용 (1-2줄)
- 영향 범위
- Todo 항목 수
- 검증 필요 사항
