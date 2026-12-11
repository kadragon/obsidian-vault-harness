# Reference Branch — 참고자료·수집물 → `_Sources` + `_Wiki`

> 파일명이 `mode-*` 규약을 따르지 않는 이유: action/reference는 사용자가 고르는 실행 모드가 아니라
> 스킬이 문서를 판별한 분류 결과다 (`docs/runbook.md` § Harness Asset Placement & Naming).

`01_Inbox/reference/`와 `01_Inbox/scraps/`에 사용자가 넣은 파일(PDF, HWPX, 웹 클립, 참고 문서)을 반자동으로 위키 레이어에 반영한다. `scraps/`는 웹 클립 전용 수집함이며 처리 절차는 `reference/`와 동일하다.

**워커 규약**: 이 문서는 `inbox-reference-worker`가 읽는다. 워커는 사용자와 대화할 수 없고 다른 에이전트를 호출할 수 없다. "확인 필요"는 전부 보고의 `열린 질문`으로 반환하고, 원본 삭제는 오케스트레이터 몫이다.

## 먼저 확인할 파일

- `AGENTS.md`
- `_Wiki/workflow.md`
- `_Wiki/contracts.md`

세 파일을 기준으로 레이어 역할과 문서 계약을 맞춘다.

## 기본 원칙

- `01_Inbox/reference/`, `01_Inbox/scraps/`는 LLM 수집함이다.
- `01_Inbox/action/`은 별도 갈래(action-branch.md)에서 처리한다.
- `90_Archive/`, `99_Template/`, `.obsidian/`은 수정하지 않는다.
- 기존 활성 노트를 갱신할 때는 관련 링크를 얇게 추가하는 수준을 우선한다.

## 트리거 해석

- 사용자가 파일 없이 텍스트를 직접 붙여넣은 경우, 그 텍스트를 단일 참고자료로 처리한다. `01_Inbox/reference/`·`01_Inbox/scraps/`를 추정 탐색하지 않는다.
- 사용자가 파일명을 명시하면 그 파일만 처리한다.
- 파일명을 말하지 않고 `01_Inbox/reference` 또는 `01_Inbox/scraps`만 언급하면 해당 디렉터리 최신 파일부터 확인한다.
- 최신 파일이 여러 개면, 바로 처리하기보다 후보를 짧게 보여주고 어느 파일인지 확인한다.

## 처리 순서

### 1. 소스 확인

- `01_Inbox/reference/` 또는 `01_Inbox/scraps/`에서 대상 파일을 찾는다.
- 단, 인라인 텍스트 입력이면 파일 탐색을 건너뛰고 제공된 텍스트와 맥락 힌트를 소스로 삼는다.
- 파일 형식과 제목, 관련 업무 맥락을 파악한다.
- 필요하면 `docs/runbook.md` → Vault Lookup을 따라 관련 노트를 검색하고 기존 wiki 페이지로 범위를 좁힌다.

### 1a. durable copy 확보 (원본 삭제의 전제)

원본 파일이 있으면 source note를 쓰기 전에 durable 위치로 바이트 그대로 복사한다.

- **인라인 텍스트**: 원본 파일이 없으므로 건너뛴다.
- **텍스트 파일(`.md`·`.txt`, `scraps/` 웹 클립 포함)**도 영속 사본을 만든다. `.md` 원본은 `copy --name "{원본파일명}.txt"`로 `.md.txt` 사본을 만들어 노트 린트·Markdown 중복 색인 대상에서 제외한다. 바이트는 바꾸지 않고, 반환된 실제 `wikilink`를 source note에 넣는다. `.txt`는 원래 확장자를 유지한다.

```bash
python3 .claude/skills/inbox-process/scripts/copy_verified.py copy \
  "<원본 절대경로>" "_Sources/_Assets/{도메인}" --vault .
```

- 출력 JSON의 `wikilink`(예: `[[_Sources/_Assets/기타/자료.pdf]]`)와 `relative_destination`을 기록해 둔다. 2단계 source note와 6단계 게이트가 그대로 쓴다.
- 목적지 기본값은 `_Sources/_Assets/{도메인}/`. 다른 위치가 맞다고 판단되면 복사를 강행하지 말고 `## 열린 질문`으로 보고한다.
- 스크립트는 원본을 지우지 않고 기존 파일을 덮어쓰지 않는다. 동일 내용이 이미 있으면 그 복사본을 재사용한다.
- exit 1이면 그 파일은 durable copy 없음으로 취급한다 — 6단계에서 삭제 권고 대상이 되지 않는다.

### 2. source note 작성

- 장기적으로 다시 볼 가치가 있는 자료면 `_Sources/` 아래에 source note를 만든다.
- **1a단계에서 durable copy를 만들었으면 source note는 필수다** — 게이트가 링크를 담은 노트를 요구하므로, source note 없이 wiki만 갱신하면 그 파일은 삭제되지 못하고 `_Sources/_Assets/`에 고아 사본만 남는다. source note를 만들 가치가 없다고 판단되면 durable copy를 만들지 말고 `## 열린 질문`으로 보고한다.
- source note에는 최소한 아래 내용을 넣는다.
  - 원문 식별 정보와 durable copy 경로 — 1a단계가 돌려준 `wikilink`를 그대로 쓴다. **`01_Inbox/...` 경로를 원문 링크로 기록하지 않는다** (삭제 후 죽는 링크가 된다). 접수 경로를 남길 필요가 있으면 링크가 아닌 본문 서술로 적는다
  - 인라인 텍스트 입력은 파일 경로 대신 `inline text provided by user on YYYY-MM-DD`를 기록
  - 짧은 요약
  - 핵심 포인트
  - 적용 포인트
  - 관련 페이지

### 2a. 인사발령 감지 → 인물 엔터티 갱신

**감지 조건**: 파일명에 `인사발령` 포함. 감지되지 않으면 건너뛴다.

한국교원대학교 인사발령 공문은 Handysoft 포맷이다. `references/pdf-reading.md` 절차로 본문을 얻는다.

**공문 구조 (인물 1명당 반복되는 블록)**:

```
{현재 소속 부서}
{직급}  {이름}           ← 이름은 음절 사이 공백 포함 (예: "김 유 진")
{새 소속 부서} 근무를 명함  ← 또는 "{직위}에 보함"
```

**인물별 처리**:

1. 이름 공백 제거 → 실명 도출 (예: `"김 유 진"` → `"김유진"`)
2. Vault Lookup으로 `_Wiki/entities/people/`에서 실명으로 파일명을 검색하고 `{실명}*.md`와 일치하는 파일을 센다.
   - **1건 발견**: 아래 3~4단계 실행.
     - **Golden Principle #1 예외**: 인사발령 처리 자체가 사용자의 명시적 요청이므로 GP#1 예외 적용. `contracts.md` §person-entity에 발령 이력 자동 누적이 명시되어 있어(`## 발령 이력은 인사발령 처리 시 자동 누적된다`), 오케스트레이터 확인 없이 갱신한다.
   - **2건+ 발견**: 동명이인 → 열린 질문으로 보고 ("어느 파일인지 확인 필요")
   - **0건**: 신규 인물 → `_Wiki/entities/people/{이름}.md`로 생성 (사번 미상 시 사번 부분 생략). 사번이 나중에 확인되면 파일명을 `{이름}({사번}).md`로 rename.
3. **발령 이력 기록** — `## 정보` 덮어쓰기 전에 이전·신규 값을 `## 발령 이력` 테이블에 append:
   - `## 발령 이력` 섹션이 없으면 `## 관련 업무` 앞에 새로 삽입:
     ```
     ## 발령 이력

     | 발령일 | 이전 부서 | 발령 부서 | 이전 직급 | 현재 직급 |
     |--------|----------|----------|----------|----------|
     ```
   - 이전 `## 정보` 값 + 인사발령 문서의 신규 값을 한 행으로 추가 (발령일 = 문서 효력일, YYYY-MM-DD):
     ```
     | 2026-07-01 | 총무과 | 교수부 학사관리과 | 주무관 | 행정주사보 |
     ```
   - 내선은 이력에 포함하지 않는다 (현재 `## 정보`에 유지됨).
4. **`## 정보` 갱신**:
   - `부서`: **새 소속 부서** (발령 전 현재 소속이 아님)
   - `직급`: 발령 문서의 직급
   - `내선`: 문서에 없으므로 기존 값 그대로 유지
5. `_Wiki/index.md` 개별 등재 금지 — 폴더 자체가 색인 (`contracts.md`)

보고: 갱신된 인물 목록(이력 추가 포함), 열린 질문(신규·동명이인) 목록.

### 3. wiki 반영

- 관련 topic, entity, synthesis 페이지가 이미 있으면 링크로 연결한다. 기존 페이지 **본문** 갱신은 `AGENTS.md` GP#1의 사용자 승인 범위 안에서만 한다 — 요청이 `_Wiki/` 갱신을 범위로 지정했으면(예: "위키에 반영해줘" — 워커는 프롬프트의 `_Wiki 기존 페이지 본문 갱신 범위: yes` 필드로 받는다) 갱신하고, 아니면 얇은 링크 추가만 하고 본문 수정 필요는 `## 열린 질문`으로 보고한다. 이 문단이 reference 갈래의 기존 페이지 수정 절차 SSOT다.
- 없고 재사용 가치가 분명하면 새 page를 만든다.
- 새 page는 `_Wiki/contracts.md`의 섹션 계약을 따른다.

### 4. 활성 노트 연결

- `10_Areas`, `12_Projects`, `14_Changes` 중 직접 관련 있는 노트가 있으면 관련 링크를 추가한다.
- 링크는 상위 요약 또는 synthesis로 연결하고, 원문 링크만 던져놓지 않는다.

### 5. 색인과 로그 갱신

- `_Wiki/index.md`에는 새 wiki 페이지(topics·refs·syntheses·entities)만 진입점으로 추가한다. source note는 등재하지 않는다 — `catalog.py`가 찾는다.
- `_Wiki/log.md`에 `## [YYYY-MM-DD] ingest | 제목` 형식으로 기록한다.

### 6. 삭제 권고 (워커는 삭제하지 않음)

1~5단계가 모두 성공적으로 끝난 파일은 **삭제 게이트를 통과한 건만** `## 삭제 권고 (reference)` 목록으로 보고한다. 파일별 `source`(Inbox 원본)·`note`(최종 source note)·`durable`(실제 사본)·`branch: reference`·`source_sha256`와 완료 여부·보류 사유를 반환한다(`cleanup-manifest.md`). 오케스트레이터가 최종 품질·노트 해시를 확정해 그대로 쓴다. **워커는 직접 삭제하지 않는다** — 오케스트레이터가 일괄 삭제한다 (SKILL.md 5단계-4).

```bash
python3 .claude/skills/inbox-process/scripts/copy_verified.py verify-link \
  "<원본 절대경로>" "<source note 경로>" "<durable copy 경로>" --vault .
```

exit 0 = durable copy 존재 + 원본과 SHA-256 동일 + 노트 본문에 그 wikilink가 실재(첨부 임베드 `![[...]]`도 인정). 세 조건이 모두 참일 때만 권고한다. 노트 경로는 볼트 기준 상대경로도 절대경로도 받는다. 코드블록·인라인 코드·HTML 주석 안의 링크는 통과로 치지 않으므로, 예시로 적은 경로가 삭제를 승인하는 일은 없다.

**삭제 권고에서 제외**할 건 (목록에 넣지 않음):
- 인라인 텍스트 입력이라 원본 파일이 없는 건
- ingest가 부분 실패이거나 열린 질문이 남아 있는 건
- `verify-link`가 exit 1이거나 아예 돌리지 않은 건 → `UNVERIFIED: <원인>`으로 보고한다. 추정으로 통과시키지 않는다

텍스트 파일도 사본과 `verify-link`를 통과해야 한다. reference 갈래는 `text-absorbed`를 쓰지 않는다. 워커는 원본을 삭제하지 않고, 메인이 `cleanup_completed.py --apply`로 완료건을 실제 삭제한다.

보존 사유가 있으면 보고의 열린 질문 항목으로 반환한다 (워커가 사용자 지시를 기다리지 않음).

## 파일 형식 주의

- `.pdf`: `references/pdf-reading.md` 절차 (분류 → PyMuPDF → 필요 시 OCR). 원본이 아니라 `read_path`를 읽고, `error`·OCR 실패 건은 건너뛰고 보고한다.
- `.txt`, `.md`: Read 도구로 읽는다.
- `.hwpx`: `python3 .claude/lib/hwpx_text.py "<파일>" --out "$(python3 -c 'import tempfile;print(tempfile.gettempdir())')/hwpx_<파일명>.md"`로 추출한 뒤 추출본을 Read한다(추출본은 볼트 밖 임시 경로에 둔다 — 볼트 안에 쓰면 vault_lint가 노트로 취급한다). exit 3(`UNVERIFIED`: 도구 부재·추출 실패)일 때만 아래 맥락 기반 판단으로 내려가고, 그 사유를 보고에 남긴다.
- `.hwp`(0단계 변환 실패분 — 헬퍼는 `NEEDS_HWPX`로 거부), `.xlsx`, `.docx`: 내용 직접 파싱 불가. 파일명·사용자 설명·주변 맥락으로 판단. 불확실하면 보고의 열린 질문으로 "핵심 내용 확인 필요"를 반환한다 (워커가 사용자에게 직접 묻지 않음).

## 기본 산출물

가능하면 한 번의 ingest에서 아래를 끝낸다.

1. source note 1건 생성 또는 갱신
2. wiki page 1건 이상 생성 또는 갱신
3. 관련 active note 링크 추가
4. `index.md`, `log.md` 갱신
5. durable copy 1건 (1a단계) + `verify-link` 통과 건의 **삭제 권고 목록 보고** (삭제는 오케스트레이터)

## 출력 방식

오케스트레이터에 아래를 짧게 보고한다 (워커는 사용자와 직접 대화하지 않음).

- 어떤 파일을 처리했고 어떤 파일을 삭제 권고에 넣었는지 (또는 보류 사유)
- 어떤 source/wiki/active note를 만들거나 갱신했는지
- 아직 남은 열린 질문이 있는지
