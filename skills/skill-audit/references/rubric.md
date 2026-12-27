# skill-audit 루브릭

등급 체계(BLOCKER 하나면 F, 아니면 MAJOR 개수로 S/A/B/C)는
[토스 Skill 품질 Rubric](https://toss.tech/article/skill-quality-rubric)을 따른다.
R2·R3·R4·R5는 [Anthropic Agent Skills 모범 사례](https://platform.claude.com/docs/ko/agents-and-tools/agent-skills/best-practices)가 근거다 (2026-12-27 확인).

frontmatter 파싱·`name` 형식·`description` 길이·깨진 링크 같은 형식 검사는 `skills-lint`가 맡는다. 여기서는 다시 보지 않는다.

## 심각도

| 심각도 | 뜻 | 등급 |
|---|---|---|
| BLOCKER | 스킬이 동작하지 않거나 규격 위반. 의미 판정 전에 멈춘다 | 하나라도 있으면 F |
| MAJOR | 동작은 하지만 잘못 불리거나 맥락을 낭비한다 | 0개 S, 1–2 A, 3–4 B, 5+ C |
| MINOR | 고치면 좋다 | 등급에 넣지 않는다 |

## 리소스 (R) — `scripts/check.py`가 판정

| ID | 항목 | 심각도 |
|---|---|---|
| R0 | frontmatter가 없거나 닫히지 않음 | BLOCKER |
| R1 | 템플릿 placeholder가 SKILL.md에 남아 있음 | BLOCKER |
| R2 | `references/` 문서가 다른 문서로 이어짐 (SKILL.md에서 한 단계 깊이만) | MAJOR |
| R3 | 100줄 넘는 `references/` 문서 맨 위(40줄 안)에 목차가 없음 | MAJOR |
| R4 | `name`에 예약어 `anthropic` · `claude` | BLOCKER |
| R5 | `name` / `description`에 XML 태그 | BLOCKER |
| R6 | `scripts/` · `references/`의 `.py` · `.sh` 문법 오류 | BLOCKER |
| R7 | `scripts/` · `references/`의 파일을 SKILL.md가 언급하지 않음 (안 읽히는 번들) | MAJOR |
| R8 | 고정 동작·계산을 지시문으로 모델에게 시킴. 스크립트로 옮긴다 | MAJOR (모델 판정) |

## 트리거 (T) — 모델이 판정

판정마다 근거로 description이나 본문의 해당 문장을 인용한다. 인용할 문장이 없으면 지적하지 않는다.

| ID | 항목 | 심각도 |
|---|---|---|
| T1 | description에 **무엇을** 하는지가 없다 | MAJOR |
| T2 | description에 **언제** 쓰는지(상황·트리거 문구)가 없다 | MAJOR |
| T3 | description과 본문이 하는 일이 다르다 | MAJOR |
| T4 | 트리거 조건이 본문에만 있다 (모델은 description만 보고 스킬을 고른다) | MAJOR |
| T5 | 트리거 범위가 너무 넓어 관계없는 요청에도 걸린다 | MAJOR |
| T6 | 쓰지 말아야 할 때(다른 스킬·도구와의 경계)가 없다 | MINOR |

## 의미 지적 JSON 형식

`check.py --semantic FILE`이 읽는다. 등급은 스크립트가 다시 계산한다.

```json
[
  {"skill": "my-skill", "id": "T2", "severity": "MAJOR", "message": "description: \"...\" — 언제 쓰는지 없음"}
]
```
