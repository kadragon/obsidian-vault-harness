---
name: knue-report-draft
description: |
  한국교원대학교 개조식 보고서 작성·HWPX 수정(사업 계획안·추진·검토·결과·상황·회의 보고, 행사·평가 계획, 성과지표·실적보고서, 중기재정운용계획). 볼트에서는 report-draft보다 우선.
  보고서 수정은 첨부·노트·대화로 판별하고 불명확할 때만 묻는다. 발신은 knue-gongmun-draft, 주간회의는 weekly-report-compile, 과업심의 보완요청은 gwaeop-simui-review, 납품 검수는 deliverable-review.
---

# KNUE 보고서 작성·수정

report-draft 위에 KNUE 관행을 덧씌운다. 절차·lint·게이트(G1~G4)는 report-draft가 정하고, 이 스킬은 근거 위치와 기관 관행만 더한다.

## 절차

1. Skill 도구를 "report-draft"로 호출해 절차를 로드한다. 이후 그 절차(A 작성 / B 수정, 공통 게이트, 완료 보고)를 따른다.
2. report-draft Step 1의 **기관 관행 문서**는 이 스킬의 `references/knue-house-style.md`다. 함께 Read하고, 일반 규칙(`style-rules.md`)과 다르면 이 문서 첫머리의 우선순위를 따른다.
3. 근거는 볼트에서 모은다: 프로젝트 폴더(`12_Projects/…`)의 노트·기존 보고서·조사 결과, 업무 노트(`10_Areas/…`).
4. A3에서 스타일 참조 파일이 필요하면 `knue-house-style.md` §8 표본 중 같은 유형의 파일을 쓴다.
5. 본부가 배포한 서식이면 `knue-house-style.md` §7의 고정 골격과 제출 전 점검을 적용한다. lint는 `--allow-numbered`로 돌린다.

## KNUE 고정 사항

- 부서명은 `정보전산원`이다. 2026. 7. 이전 문서의 `교육정보원`은 새 보고서에 쓰지 않는다.
- 정보전산원 보고서는 `○`, 본부 배포 서식은 서식의 `◦`를 유지한다.
- 본문 문단은 양쪽 정렬이다. 좌정렬은 쓰지 않는다. 스타일 참조 파일의 `paraPr`가 `LEFT`면 `header.xml`에서 `JUSTIFY`로 바꾼 뒤 패키징한다.
- hwpx를 만들거나 고친 뒤 `python3 .claude/skills/knue-report-draft/scripts/check_align.py <결과.hwpx>`가 exit 0이어야 한다(G3 다음).
- 사용자 직접 지시는 `docs/harness-log.md` 규칙 근거 표에 있다. 관행 문서보다 우선한다.
