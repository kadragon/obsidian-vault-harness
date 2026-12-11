# Status Sync — Design Rationale

판정은 사실상 이진 분류이고 후보는 수십 개 규모. 토큰을 세 단계로 깎는다:

1. `scan.py`가 명확한 케이스(`auto_close`/`keep_open`)를 결정적으로 분리.
2. review 후보는 scan.py가 **맥락·할 일 섹션 발췌**만 JSONL 번들로 추출 —
   메인도 서브도 원본 `.md`는 Read하지 않는다.
3. 판정은 Read만 가진 전용 `status-judge`를 **1회 배치 호출**. N번 spawn
   하지 않으므로 부팅 오버헤드가 노트 수와 무관.

폴더별 템플릿 차이(할 일/맥락/결과 헤딩)는 `scripts/note_sections.py`의 `PROFILES` 목록에서만
정의하고, 그 뒤 파이프라인은 폴더를 구분하지 않는다. 새 폴더가 생기면 프로파일
한 줄만 추가하면 된다.

승인 루프 중간에 메인이 본문을 재확인하지 않는다 — scan 결과와 judge TSV만으로
적용한다.

## Task dates

`apply.py add-todo` records the creation date (`➕`) as today and leaves the due date
(`📅`) out when no deadline is known. Callers may pass `--due YYYY-MM-DD` for an
explicit deadline; the value must be a valid calendar date, and weekend dates are
preserved. Existing task dates are never normalized by status-sync.

## 구식 14_Changes 인시던트 템플릿 (2026-07-10 확인, 2026-12-12 해결)

`14_Changes/incident/` 초기 노트 일부는 현재 템플릿(`## 발생 정보` / `## 할 일` /
`## 처리 결과`)이 아니라 더 오래된 변형을 쓴다:

- 컨텍스트 헤딩이 `## 발생일 / 사용자`(또는 `## 🛠 오류 발생일 / 🙋‍♂️ 사용자`).
- 할 일·결과가 `## 처리 방안` 한 섹션에 합쳐져 있음 — 체크박스가 할 일, 그 밖의 줄(하위
  불릿 등)이 결과.

예전에는 두 발췌가 모두 빈 문자열로 review 번들에 들어가 `status-judge`가 근거 없이
KEEP을 반환했고, 여러 건이 동시에 비면 TSV 줄을 잘못된 경로에 대입하는 사고(경로 중복·
판정 누락)도 있었다.

현재 처리(`scripts/note_sections.py`의 `CHANGES` 프로파일):

- `context` 정규식이 `발생일 / …` 헤딩도 받는다.
- `_todo_fallback`(`처리 방안`)는 노트에 `할 일`/`Todo` 섹션이 **없을 때만** 할 일 섹션으로
  읽는다 — 현재 템플릿 노트의 판정은 그대로다.
- 같은 섹션이 할 일과 결과를 겸하면 결과 판정(`result_filled`)은 체크박스 줄과 그
  아래 들여쓴 줄(하위 불릿·메모)을 빼고, 들여쓰지 않은 일반 줄만 본다. 체크박스만 있는
  노트는 결과가 없는 것으로 보고 review로 보낸다 — 들여쓴 메모가 "회신 대기"일 수 있다.
- `add-todo`(`first_task_section`)는 `처리 방안`에 쓰지 않는다 — 결과가 섞인 섹션이라
  새 할 일이 결과 뒤에 붙는다. 대체 섹션은 읽기 전용이다.

회귀 테스트: `tests/test_contract.py`의 legacy incident 블록(review 번들 진입점).
