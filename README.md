# skills

한국어 | [English](README.en.md)

에이전트 스킬 모음. Claude Code 플러그인과 `npx skills add` 양쪽으로 설치할 수 있다.

## 설치

```bash
# skills.sh
npx skills add seungdeok/skills

# Claude Code 플러그인
/plugin marketplace add seungdeok/skills
/plugin install seungdeok@skills
```

## 스킬

| 스킬 | 설명 |
|---|---|
| [skill-audit](skills/skill-audit) | 스킬을 결정적 검사 → 의미 판정 순으로 점검하고 S/A/B/C/F 등급을 낸다 |
| [gh-attach](skills/gh-attach) | gh CLI `--attach`로 이슈·PR·댓글에 이미지·동영상을 올린다. 버전·파일·권한을 먼저 점검한다 |

## 외부 스킬

자주 쓰는 외부 스킬. 복사하지 않고 링크만 건다. **이 레포 스킬과 맞물림** 열이 채워진 것은 이 레포의 스킬이 직접 같이 쓴다.

| 스킬 | 출처 | 용도 | 이 레포 스킬과 맞물림 |
|---|---|---|---|
| `skills-lint` | [jha0313/skills_repo](https://github.com/jha0313/skills_repo) (MIT) | 결정적 형식 검사. `--root` · `--json` · `--fail-on`으로 CI에 바로 붙는다 | 설치돼 있으면 `skill-audit` 1단계가 먼저 돌린다 |
| `codex-review` | 〃 | 다른 제공사 모델(Codex)에게 리뷰를 위임하는 로컬 게이트 | |
| `pr-review-lite` | 〃 | GitHub Actions에서 PR마다 도는 원격 게이트 | |
| `into` | 〃 | 자료를 읽는 순서(뼈대)로 정리 | |
| `improve-token-efficiency` | 〃 | 세션 로그에서 프로젝트별 토큰·비용 집계 | |
| `ai-readiness-cartography` | 〃 | 레포가 얼마나 에이전트 친화적인지 점수화 | |
| `chief-of-staff-lite` · `chief-recap` | 〃 | 메인 → 리드 → 작업자 세션 배정과 보고. 둘이 같은 트래커를 읽으므로 같이 쓴다 | |
| `pstack` | [cursor/plugins](https://github.com/cursor/plugins) | 엄격한 에이전트 워크플로·원칙·리뷰 (플러그인) | |
| `cloudflare` | [cloudflare/skills](https://github.com/cloudflare/skills) (Apache-2.0) | Workers · Agents SDK · MCP 서버 구축 | |
| `marketing-skills` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | SEO · 카피라이팅 · CRO · 가격 · 런칭 등 (플러그인) | |

- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic 공식 스킬 모음
- `workflow-orchestrator`(jha0313/skills_repo)는 조율만 하고 전부 위임해서 사람 게이트형 파이프라인과 충돌한다. **설치 스크립트에서 뺐다.**

### 한 번에 설치

[`scripts/setup-external.sh`](scripts/setup-external.sh)가 위 스킬과 플러그인(`pstack`, `marketing-skills`)을 전역(user scope)으로 설치한다.
`npx`와 `claude` CLI가 필요하다.

```bash
./scripts/setup-external.sh
```

`npx skills add`는 항상 최신을 가져온다. 재현되는 것은 **같은 스킬 목록까지이고, 같은 버전은 아니다.**

### 플러그인을 직접 설치할 때

이 레포는 플러그인 설정을 `.claude/settings.json`에 커밋하지 않는다. 스크립트 대신 손으로 설치하려면:

```
/plugin marketplace add cursor/plugins
/plugin install pstack@cursor-plugins

/plugin marketplace add coreyhaines31/marketingskills
/plugin install marketing-skills@marketingskills

# cloudflare MCP 서버까지 원할 때 (스킬만이면 스크립트로 충분)
/plugin marketplace add cloudflare/skills
/plugin install cloudflare@cloudflare
```

## 구조

```
skills/<skill-name>/
├── SKILL.md            # 100줄 미만
├── references/         # 상세 문서 (필요할 때만 읽음)
├── scripts/            # 고정 동작, 계산, 검증
├── tests/run_tests.py  # 표준 라이브러리만
└── evals/cases.json    # 평가 사례 3개 이상 (지시문보다 먼저)
```

새 스킬은 `skills/_template/`을 복사해서 시작한다. 작성 룰은 [CLAUDE.md](CLAUDE.md), PR 룰은 [CONTRIBUTING.md](CONTRIBUTING.md).

## 정합성 검사

```bash
python3 scripts/check_repo.py          # 구조 + 목록 + 개인정보
python3 scripts/check_repo.py --tests  # + 각 스킬 tests/run_tests.py
python3 scripts/test_check_repo.py      # check_repo.py 자체 회귀 테스트
python3 skills/skill-audit/scripts/check.py skills --fail-on major  # 스킬 품질 (룰 14·15 등)
```

CI가 push와 PR마다 `--tests`로 돌린다.

> 체크 스크립트는 **구조와 목록 불일치만** 잡는다. 통과했다고 룰을 지킨 게 아니다 —
> 표준 라이브러리 사용, 섹션 구성, 승인 정책 등은 리뷰에서 본다.

## 라이선스

[MIT](LICENSE)
