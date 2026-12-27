# skill-audit 루브릭

등급 체계(BLOCKER 하나면 F, 아니면 MAJOR 개수로 S/A/B/C)는
[토스 Skill 품질 Rubric](https://toss.tech/article/skill-quality-rubric)을 따른다.
R2·R3·R4·R5는 [Anthropic Agent Skills 모범 사례](https://platform.claude.com/docs/ko/agents-and-tools/agent-skills/best-practices)가 근거다 (2026-12-27 확인).

frontmatter 파싱·`name` 형식·`description` 길이·깨진 링크 같은 형식 검사는 `skills-lint`가 맡는다. 여기서는 등급에 넣지 않는다.
frontmatter가 없거나 닫히지 않으면 `check.py`는 그 스킬을 채점하지 않고 입력 오류(exit 2)로 돌려보낸다.

## exit 코드

| 코드 | 뜻 |
|---|---|
| 0 | `--fail-on` 이상 지적 없음 |
| 1 | `--fail-on`(기본 blocker) 이상 지적 있음 |
| 2 | 입력 오류: 경로, 읽을 수 없는 파일·폴더(SKILL.md · references · scripts), frontmatter, `--semantic` 형식. 등급이 아니다. 여러 스킬 중 일부만 오류면 나머지는 등급이 나온다 |

## 심각도

| 심각도 | 뜻 | 등급 |
|---|---|---|
| BLOCKER | 스킬이 동작하지 않거나 규격 위반. 의미 판정 전에 멈춘다 | 하나라도 있으면 F |
| MAJOR | 동작은 하지만 잘못 불리거나 맥락을 낭비한다 | 0개 S, 1–2 A, 3–4 B, 5+ C |
| MINOR | 고치면 좋다 | 등급에 넣지 않는다 |

## 리소스 (R) — `scripts/check.py`가 판정

| ID | 항목 | 심각도 |
|---|---|---|
| R1 | 템플릿 placeholder가 SKILL.md에 남아 있음 (`name: skill-name`, 템플릿 description, 템플릿 줄이 **줄 전체로** 그대로 남은 경우만), 또는 `evals/cases.json`의 사례 중 하나라도 템플릿 값(`query`, `skills: ["skill-name"]`, `관찰 가능한 기대 동작 N`)이 그대로 남아 있음 | BLOCKER |
| R2 | `references/` 문서가 스킬 안의 다른 `.md`로 링크함 (SKILL.md에서 한 단계 깊이만). 자기 앵커, SKILL.md 역링크, 코드 블록(들여쓴 펜스·인라인 코드 포함), HTML 주석, `[^1]:` 각주, 없는 파일은 제외 | MAJOR |
| R3 | 100줄 넘는 `references/` 문서 맨 위(40줄 안)에 목차가 없음 | MAJOR |
| R4 | `name`에 예약어 `anthropic` · `claude` (대소문자 무시) | BLOCKER |
| R5 | `name` / `description`에 XML 태그. `<topic>` 같은 꺾쇠 placeholder도 태그로 본다 | BLOCKER |
| R6 | `scripts/` · `references/`의 `.py` 문법 오류, `.sh` 문법 오류 (shebang이 bash/sh이거나 없을 때만 `bash -n`) | BLOCKER |
| R7 | `scripts/` · `references/`의 파일을 SKILL.md·다른 번들 파일 어디서도 언급하지 않음 (안 읽히는 번들 후보). 숨김·벤더 폴더, `__init__.py` 제외. 실제로 읽히는지는 관찰로 확인한다 (CLAUDE.md 룰 19) | MINOR |
| R9 | SKILL.md가 UTF-8이 아님. 깨진 글자를 치환해 검사했으니 결과를 그대로 믿지 않는다 | MINOR |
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
모든 항목에 `skill` · `id` · `severity` · `message`가 있어야 하고, `skill`은 검사한 스킬의 `name`과 같아야 한다. 아니면 exit 2.

```json
[
  {"skill": "my-skill", "id": "T2", "severity": "MAJOR", "message": "description: \"...\" — 언제 쓰는지 없음"}
]
```
