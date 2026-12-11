# Eval Criteria

Note quality evaluation for `통합학사시스템` vault. Agent creates note (generator); separate evaluation pass checks it (evaluator). Separation prevents leniency drift.

## Criteria

### 1. Frontmatter Completeness (30%)

All required fields present and non-empty.

| Score | Description |
|-------|-------------|
| 5 | All required fields present, values conform to schema (`type`, `status` enum-valid) |
| 3 | `change_type` missing on a change note (incident/improvement) |
| 1 | `type` or `status` missing, or `status` not in enum |

Required frontmatter by note kind (per `99_Template/_메타데이터 규칙.md` — `date created`/`date modified` are Linter-managed, NOT authored; 태그는 본문 `## 관련` 인라인, frontmatter 아님):
- `_업무사안.md` (work) — `type: work`, `status`
- `_인시던트.md` (change) — `type: change`, `change_type: incident`, `status`
- `_개선.md` (change) — `type: change`, `change_type: improvement`, `status`
- `_교육.md` (training) — `type: training`, `status`

`status` 허용값: `open | in-progress | hold | closed | active` (그 외는 위반).

**선택 필드 `doc_date` / `recv_date`** (2026-07-30 신설, 공문 유래 노트) — 있으면 `YYYY-MM-DD` 형식이어야 하며 `check-template.py` Check 2c가 검사한다. **부재는 감점 아님**(공문 아닌 건은 생략이 정상). 단 값이 있으면 **원본 시행일·접수일과 일치하는지는 사실검증 대상**이다.

**How to test:** `python3` 또는 Read로 frontmatter 파싱 — `type` 존재, `status` enum 일치, change 노트는 `change_type` 확인. `check-template.py` 훅과 동일 기준.

### 2. Tag Correctness (25%)

`#업무/` and `#부서/` tags follow `docs/conventions.md` → tag rules.

**선택 필드 `#부서/`** (2026-08-02 강등) — 실측 미보유 56/201(28%)로 관행이 아니다. 있으면 `validate-tags.sh`가 형식을 검증하지만 **부재는 감점 아님**. 아래 채점표의 "tag missing entirely"는 `#업무/` 기준이다.

| Score | Description |
|-------|-------------|
| 5 | Tags pass `validate-tags.sh` and are semantically correct |
| 3 | Mechanical form correct; area assignment questionable |
| 1 | Forbidden prefix, unknown area, or `#업무/` missing entirely |

**How to test:** 훅에 노트 **절대경로**를 PostToolUse JSON으로 먹인다 — `printf '{"tool_input":{"file_path":"<절대경로>"}}' | bash .claude/hooks/validate-tags.sh` (인자 없이 호출하거나 상대경로면 stdin이 비어 무음 통과한다). 그 다음 area 배정이 노트 내용과 맞는지 판단한다.

> **훅 무음 ≠ 태그 존재.** `validate-tags.sh`는 **발견한 태그의 형식**만 검증하므로 태그가 하나도 없으면 무음이다. `#업무/` 부재는 `check-template.py` Check 5가 별도로 잡는다(단 `20_Training/`과 `10_Areas/과업심의/`의 심의 서식은 검사 범위 밖 — 2026-08-02 제외. `20_Training/`은 미보유 71%로 관행이 아니어서 `_교육.md` 템플릿의 `- #업무/`도 함께 제거했으므로 **교육 노트의 `#업무/` 부재는 위반이 아니다**). `#부서/` 부재는 **어느 훅도 잡지 않으며 감점 대상도 아니다** — 선택 필드로 강등됐다(2026-08-02).

### 3. Template Adherence (25%)

**이 기준은 `check-template.py` Check 4가 기계적으로 판정한다. 평가자는 훅 결과를 신뢰하고 재판정하지 않는다** (2026-07-30). 훅 경고가 없으면 5점이다.

**적용 범위: `10_Areas/`의 `type: work` 노트뿐이며, `10_Areas/과업심의/`의 심의 서식은 제외한다.** `type: reference` 등 다른 종류는 업무사안 템플릿을 쓰지 않는 것이 정상이라 검사하지 않는다. 과업심의 폴더에서 제외되는 것은 회차마다 재생산되는 **심의 서식**(파일명에 `심의의견`·`사업목록`·`검토의견`·`과업심의_프로세스` — `사업 개요`/`과업내용 적정성` 구조)뿐이다. 같은 폴더의 회차 위원회 노트·서류 요청 노트는 **진짜 업무사안이라 계속 검사한다** (실측 18건 중 3건, 회차마다 새로 생김 — 폴더째 제외하면 이 갈래가 영구 무게이트가 된다. 2026-08-02, PR #21 리뷰 반영).

채점 대상은 **필수 앵커 2개의 존재**뿐이다. 허용 표기는 **두 장치**가 만든다 — (1) 비교 전 선행 기호(이모지·ZWJ·variation selector·구두점) 제거, (2) `할 일`만 동의어 `해결 방안` 추가 허용:

| 앵커 | 동의어 | 통과 예 |
|------|------|------|
| 관련 | 없음 | `## 관련` · `## 🙋‍♂️ 관련` |
| 할 일 | `해결 방안` | `## 할 일` · `## 해결 방안` · `## 🛠 해결 방안` |

**위반이 아닌 것 — 감점하지 말 것:**
- 이모지 별칭 사용 (실측 202건 중 116건이 `## 🙋‍♂️ 관련`, 115건이 `## 🛠 해결 방안` — 다수 관행이다)
- 템플릿 5섹션 외 **자유 섹션 추가** (`## 요청 개요`, `## 이슈 요약`, `## 1. 관련 근거` 등 — 136건이 보유)
- `## 현황`·`## 처리 결과`·`## 관련 문서`를 **근거 없어 생략**한 것 (content-conditional: 실제 내용 없으면 섹션째 생략이 원칙)
- `#` 제목의 날짜 프리픽스 **부재** — 프리픽스 규칙은 폐기됐다(2026-07-30, 준수율 64/202). 날짜는 `doc_date` frontmatter로 기록한다. 프리픽스가 **있는** 것도 감점하지 말 것 (기존 64건은 GP#1로 불변)

| Score | Description |
|-------|-------------|
| 5 | 필수 앵커 2개 존재 (별칭·자유 섹션·content-conditional 생략은 모두 5점) |
| 3 | 필수 앵커 1개 부재 |
| 1 | 필수 앵커 2개 부재; 템플릿 구조 없는 맨 텍스트; **또는 `- [[ ]]` 같은 빈 wikilink 플레이스홀더가 남아있음(생략하지 않고 억지로 채운 흔적)** |

**How to test:** 훅을 직접 돌린다 — `printf '{"tool_input":{"file_path":"<절대경로>"}}' | python3 .claude/hooks/check-template.py`. **`python`이 아니라 `python3`** — 비대화형 셸엔 `python` 별칭이 없어 `command not found`로 죽고, 그 무출력이 "통과"로 오독된다. **경로는 절대경로여야 한다** (상대경로면 훅이 파일을 못 찾아 무음 종료 → 검사한 줄 알고 넘어간다). 무출력이면 기준 1·3·4가 통과다 (기준 2는 `validate-tags.sh` 소관 — 위 기준 2 참조). 헤딩을 눈으로 템플릿과 대조하지 말 것 — 그 방식이 다수 관행을 위반으로 오판한 원인이다.

### 4. Wikilink Style (10%)

Internal links use plain `[[노트명]]`. 채점 대상은 **노트 임베드**(`![[노트명]]`)뿐이다 — 첨부 파일 임베드(`![[파일.pdf]]` 등 `.claude/lib/note_rules.py` `ATTACHMENT_EXT` 확장자)는 `AGENTS.md` GP#2가 허용하므로 감점하지 않는다. 규칙의 SSOT는 GP#2이고 이 기준은 그 예외를 반영할 뿐이다.

| Score | Description |
|-------|-------------|
| 5 | No note embeds; all internal note links are `[[link]]` style (attachment embeds allowed) |
| 1 | Note embed `![[노트명]]` present without explicit user request |

Note: Binary criterion — scores 2/3/4 not applicable. Either note embeds exist (1) or they don't (5).

**How to test:** `check-template.py` Check 1 (`.claude/lib/note_rules.py`) — 같은 GP#2 판정을 쓴다.

### 5. Wiki Feedback Loop (10%)

Operational note feeds back into `_Wiki/` when domain threshold reached.

| Score | Description |
|-------|-------------|
| 5 | Domain has <20 notes — no MOC required, note complete |
| 5 | Domain has 20+ notes — MOC exists and this note is linked (both map to 5: threshold not triggered in first case) |
| 2 | Domain has 20+ notes — MOC exists but note not registered |
| 1 | Domain has 20+ notes — MOC missing entirely |

**How to test:** Count notes in domain. If ≥20, check `_Wiki/topics/{도메인}-운영-MOC.md` exists and references this note.

## Pass Threshold

- All criteria ≥ 3 (no dimension broken)
- Weighted average ≥ 3.5

Below threshold → findings become fixes in same session before note is committed.

## 기계 검사 커버리지 — LLM 평가를 부르기 전에 확인 (2026-07-30)

5개 기준은 **전부 "How to test"가 결정론적**이고, 그중 4개는 이미 훅이 실행한다:

| 기준 | 기계 검사 | 기계가 **못 잡는** 잔여분 |
|------|-----------|-----------|
| 1 Frontmatter | `check-template.py` Check 2·2b·2c·3·6 (Check 3은 incident·improvement 양쪽, Check 6은 change 노트의 `system`·`date`·`screen_id`와 파일명 일치) | 심의 서식의 `status:` **부재**는 위반 아님(Check 2b 면제). 값이 있으면 어휘는 계속 검증한다 |
| 2 Tag | `validate-tags.sh` → `validate_tag.py` (형식) + `check-template.py` Check 5 (`#업무/` **구체** 태그 존재 — `10_Areas`+`type: work`·`14_Changes`, 심의 서식 제외) | area 배정의 문맥 적합성. `20_Training/`의 `#업무/` 부재와 심의 서식의 `#업무/` 부재는 검사 제외이자 **위반 아님**(템플릿·서식 모두 요구하지 않음). `#부서/` 부재는 **감점 대상 아님**(선택 필드) |
| 3 Template Adherence | `check-template.py` Check 1b·4·7 (Check 7: 업무사안 본체·change 노트의 요약 callout) — **Check 4는 `10_Areas/`+`type: work`의 업무사안 **본체**(영역 루트 노트 또는 래퍼 폴더의 `_{제목}.md`) 전용 — 래퍼 폴더 안의 자식 문서(메모·수신 원문·계획서)와 `10_Areas/과업심의/`의 심의 서식(파일명 기준)은 제외** | **`14_Changes/`·`20_Training/`·`12_Projects/`·`11_Routines/` 노트의 섹션 구조는 기계 검사가 없다** — 해당 종류는 메인 스레드가 직접 본다(`inbox-process/SKILL.md` 5단계-3-a). 과업심의 **서식**만 앵커 검사 대상 아님(같은 폴더의 업무사안 노트는 검사됨) |
| 4 Wikilink Style | `check-template.py` Check 1 | — |
| 5 Wiki Feedback Loop | `moc_gate.py` (임계 도달 도메인 검출) | MOC **순방향 등록** 여부 — 노트가 MOC를 링크했는지는 grep |

### Verify a saved note

Reuse template and tag hook results when Claude reports both checks for the final write. In Codex, or whenever either result is unavailable, run the missing check from the vault root against the saved Markdown file. Replace the example path with the actual note path.

```bash
note='10_Areas/영역/노트.md'
payload=$(python3 -c 'import json, pathlib, sys
p = pathlib.Path(sys.argv[1]).resolve(strict=True)
if not p.is_file() or p.suffix != ".md" or pathlib.Path.cwd() not in p.parents:
    sys.exit("Expected a Markdown file in this vault")
print(json.dumps({"tool_input": {"file_path": str(p)}}, ensure_ascii=False))' "$note") && {
  printf '%s' "$payload" | python3 .claude/hooks/check-template.py &&
  printf '%s' "$payload" | bash .claude/hooks/validate-tags.sh
}
```

Read the output, including stderr. A finding appears in `hookSpecificOutput.additionalContext` even when the command exits zero. Resolve findings and repeat the affected check. An execution error or skipped check gives no passing result. Silence from an applicable check covers only the rules in the table above. Compare incident, improvement and training sections with their templates directly.

For the domain MOC check, run `python3 .claude/lib/moc_gate.py . --json` once per batch and inspect the affected domain. Check the recurring-incident-type threshold and forward links separately.

**따라서 `note-evaluator`의 고유 가치는 기계가 못 하는 것 하나뿐이다: 노트 본문 사실이 원본 문서와 일치하는지** (공문 번호·기한·담당자·회차 등). 회차성 반복 공문에서 선례를 베끼다 stale 값이 섞이는 위험이 실재하므로 이 검증은 버리지 않되, **조건부로만** 부른다 — 호출 조건은 `inbox-process/SKILL.md` 5단계.

## Evaluator Protocol

역할 분담 — 절차·출력 형식의 SSOT는 `.claude/agents/note-evaluator.md`다. 여기서는 누가 무엇을 보는지만 정한다.

1. **메인 스레드** — 훅 결과를 그대로 채택하고(재판정 금지), §기계 검사 커버리지 표의 "못 잡는 잔여분" 열을 직접 확인한다: area 적합성, 기준 5 MOC 순방향 등록, `10_Areas` 업무사안 외 노트 종류(incident·improvement·training 등)의 섹션 구조. 위치: `inbox-process/SKILL.md` 5단계-3-a.
2. **평가자 기본 모드** — 원본 대조 사실검증만 한다. 구조·태그·MOC는 보지 않는다. 원본 재추출은 **사실검증 대상 필드에 한정**한다(공문번호·시행/접수일·기한·담당자·회차). 위임자가 추출 산출물 경로를 넘겼으면 재사용하되, **경로가 오는 것을 전제하지 말 것** — `/tmp` 산출물은 워커가 정리했을 수 있다.
3. **평가자 `full-quality` 모드**(명시 요청 시만) — 위 5개 기준으로 채점한다. 기준 1~4·기준 5 임계는 위임자가 넘긴 훅별 결과로 판정하고, 잔여분 열만 직접 본다.
4. Below threshold(`full-quality`) 또는 사실검증 `FAIL` → 메인 스레드가 지적 항목을 고친다(AGENTS.md 위임 비용 규칙 #5). 재평가는 고친 사실 값을 원본과 다시 대조하는 데 한정한다.
5. All pass → note done.

**Anti-pattern:** "Tag form looks fine so I'll give it a 4 even though the area is wrong." Score follows evidence, not vibes. Each criterion graded independently.
