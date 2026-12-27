# 스킬 작성 룰

이 레포의 스킬을 추가·수정할 때 지키는 룰. `python3 scripts/check_repo.py --tests`가 ✅ 항목을 검사한다.
✅ (`skill-audit`) 항목은 CI가 `skills/skill-audit/scripts/check.py skills --fail-on major`로 검사한다. ❌ 항목은 스크립트가 보지 않으니 직접 지킨다.

| # | 룰 | 자동 검증 |
|---|---|---|
| 1 | 폴더명 = frontmatter `name`, 소문자-하이픈 | ✅ |
| 2 | SKILL.md 100줄 미만 | ✅ |
| 3 | `name` / `description` 필수, description 1024자 이하 | ✅ |
| 4 | 스킬 추가·제거 시 README(.en) + `.claude-plugin/marketplace.json` + `skills.sh.json` 동시 갱신 | ✅ |
| 5 | 스크립트는 파이썬 표준 라이브러리만 | ❌ 리뷰 |
| 6 | 개인 경로·이메일·토큰 금지 | ✅ |
| 7 | SKILL.md 4개 섹션 (언제 쓰나 / 단계별 완료 조건 / 검증 방법 / 하지 말 것) | ❌ 리뷰 |
| 8 | 고정 동작은 코드로, 판단만 지시문으로. 모델이 계산하지 않는다 | ❌ 리뷰 |
| 9 | 삭제·push·외부 전송은 기본 off, 매번 승인 | ❌ 리뷰 |
| 10 | 모델명·가격·버전 하드코딩 금지 (쓰면 확인 날짜 + 출처) | ❌ 리뷰 |
| 11 | 버그 수정마다 `tests/run_tests.py`에 회귀 테스트 | ❌ 리뷰 |
| 12 | 지원 종료 시 폴더 삭제 대신 `disable-model-invocation: true` 안내문으로 교체 | ✅ (줄수 예외) |
| 13 | 서드파티 스킬은 복사하지 않고 README에서 링크만 | ❌ 리뷰 |
| 14 | `references/`는 SKILL.md에서 **한 단계 깊이**만. 중첩하면 Claude가 `head -100`처럼 파일 일부만 읽을 수 있다 | ✅ (`skill-audit`) |
| 15 | 100줄 넘는 `references/` 파일은 맨 위에 목차 | ✅ (`skill-audit`) |
| 16 | `name`에 예약어 `anthropic` · `claude` 금지, XML 태그 금지 | ✅ |
| 17 | `description`에 XML 태그 금지 | ✅ |
| 18 | 여러 도메인을 다루는 스킬은 `references/`를 도메인별로 쪼갠다 (관련 맥락만 로드되도록) | ❌ 리뷰 |
| 19 | Claude의 파일 탐색을 관찰한다. 한 파일을 반복해 읽으면 그 내용을 SKILL.md로 옮기고, 한 번도 안 읽는 번들 파일은 뺀다 | ❌ 리뷰 |

룰 14–19의 출처: [Anthropic Agent Skills 모범 사례](https://platform.claude.com/docs/ko/agents-and-tools/agent-skills/best-practices) (2026-12-27 확인).

룰 2의 100줄은 Anthropic 기준(SKILL.md 본문 500줄 미만)보다 훨씬 엄격하다. 그래서 복잡한 스킬은
`references/` 분리가 사실상 강제된다 — 룰 14·15·18이 그 분리를 다룬다.

## 전제

- 설치 경로가 곧 공개 API다. 폴더명 = 스킬 `name`이고, 한 번 공개하면 이름을 바꾸지 않는다.
- 스킬 목록이 README / marketplace.json / skills.sh.json 세 곳에 있다. 하나만 고치면 체크가 실패한다.

## 새 스킬 추가 순서

1. `cp -r skills/_template skills/<name>` 후 frontmatter `name` 수정
2. **지시문보다 평가 먼저**
   1. 스킬 없이 Claude에게 일을 시켜 빠진 것을 찾는다
   2. `evals/cases.json`에 사례를 3개 이상 쓴다 (이 레포 룰: 그중 1개는 부정 사례)
   3. 스킬 없이 사례를 돌려 기준선을 잡는다
   4. 사례를 통과할 최소한의 지시문만 SKILL.md에 쓰고, 기준선과 비교하며 반복한다
3. README.md · README.en.md 스킬 표에 `| [<name>](skills/<name>) | 설명 |` 행 추가
4. `marketplace.json`의 `plugins[0].skills`에 `"./skills/<name>"` 추가
5. `skills.sh.json`의 알맞은 `groupings[].skills`에 `"<name>"` 추가
6. `python3 scripts/check_repo.py --tests` 통과 확인

평가 사례 형식과 절차의 출처: [Anthropic Agent Skills 모범 사례](https://platform.claude.com/docs/ko/agents-and-tools/agent-skills/best-practices) (2026-12-27 확인).
사례는 실행 평가 프레임워크가 아니라 틀이다. 버그 회귀는 `tests/run_tests.py`(룰 11)가 맡는다.

## 지원 종료

폴더를 지우지 않는다. SKILL.md를 아래처럼 바꾸고, 목록 세 곳에는 그대로 둔다
(skills.sh.json에서는 "지원 종료" 그룹으로 옮긴다).

```markdown
---
name: <name>
description: 지원 종료. <대체 스킬>을 쓴다.
disable-model-invocation: true
---
이 스킬은 지원 종료됐다. 대신 <대체 스킬>을 쓴다.
```
