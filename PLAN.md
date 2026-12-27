# 스킬 레포 구축 계획

내 스킬을 한 레포에서 관리하고, Claude Code 플러그인 / `npx skills add` 양쪽으로 설치되게 만든다.

## 1. 전제

- 설치 경로가 곧 공개 API다. 폴더명 = 스킬 `name`이고, 한 번 공개하면 이름을 바꾸지 않는다.
- 스킬 목록이 **README / marketplace.json / skills.sh.json 세 곳에 중복**된다. 수동 동기화는 반드시 틀어지므로 스크립트로 막는다.
- 레포가 커질수록 "내가 뭘 만들었는지" 보다 "이게 아직 동작하는지"가 문제다. 테스트 게이트를 처음부터 둔다.

## 2. 디렉토리 구조

```
skills/
├── README.md                     # 한국어, 스킬 표 + 설치법
├── README.en.md                  # 영어 (3단계에서)
├── CLAUDE.md                     # 스킬 작성 룰 (에이전트가 읽는 문서)
├── CONTRIBUTING.md               # PR 룰
├── PLAN.md
├── .claude-plugin/
│   └── marketplace.json          # Claude Code 플러그인 등록
├── skills.sh.json                # skills.sh 그룹핑
├── scripts/
│   └── check_repo.py             # 정합성 + 테스트 러너
├── .github/workflows/check.yml   # CI에서 check_repo.py --tests
└── skills/
    ├── _template/                # 복사해서 시작하는 템플릿 (체크 대상에서 제외)
    │   └── SKILL.md
    └── <skill-name>/
        ├── SKILL.md              # 100줄 미만
        ├── references/           # 상세 문서 (모델이 필요할 때만 읽음)
        ├── scripts/              # 고정 동작, 계산, 검증
        └── tests/run_tests.py    # 표준 라이브러리만
```

**`skills/` 하위에 두는 이유**: `skills/<name>/`은 skills.sh 스펙과 Claude Code 플러그인 기본 탐색 경로가
둘 다 그대로 맞아서 `marketplace.json`에 경로 오버라이드를 쓸 필요가 없다.

## 3. 작성 룰

[CLAUDE.md](CLAUDE.md) 참고. 체크 스크립트는 **구조와 목록 불일치만** 잡는다.

## 4. 단계

**1단계 — 뼈대** ✅
- 위 구조 생성, `check_repo.py` 동작 확인, `_template/SKILL.md` 작성
- CLAUDE.md / CONTRIBUTING.md 작성
- CI 워크플로 (push + PR에서 `--tests`)

**2단계 — 첫 스킬 이관**
- 기존 결과물 중 1개를 룰에 맞게 이관해서 구조를 검증 (100줄 제한이 실제로 걸리는지 확인)
- `npx skills add seungdeok/skills` 설치 테스트, `/plugin marketplace add` 설치 테스트

**3단계 — 공개 준비**
- README.en.md, LICENSE(MIT), CHANGELOG.md
- "함께 쓰는 스킬" 섹션에 서드파티 링크

## 5. 결정

1. **레포 이름** — `seungdeok/skills`, 플러그인 `seungdeok` · 마켓플레이스 `skills` (설치: `seungdeok@skills`) ✅
2. **첫 스킬** — 미정 (web-debugger, harness 계열 중 택1)
3. **공개 범위** — 현재 private. 플러그인 자동 업데이트에 SSH 리모트/인증 필요. 공개 전환 시 개인정보 룰 즉시 효력
4. **README 언어** — 한국어 기본, 영어 보조 (3단계) ✅
