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

## 함께 쓰는 스킬

이 레포에 복사하지 않고 링크만 건다.

- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic 공식 스킬 모음

## 구조

```
skills/<skill-name>/
├── SKILL.md            # 100줄 미만
├── references/         # 상세 문서 (필요할 때만 읽음)
├── scripts/            # 고정 동작, 계산, 검증
└── tests/run_tests.py  # 표준 라이브러리만
```

새 스킬은 `skills/_template/`을 복사해서 시작한다. 작성 룰은 [CLAUDE.md](CLAUDE.md), PR 룰은 [CONTRIBUTING.md](CONTRIBUTING.md).

## 정합성 검사

```bash
python3 scripts/check_repo.py          # 구조 + 목록 + 개인정보
python3 scripts/check_repo.py --tests  # + 각 스킬 tests/run_tests.py
```

CI가 push와 PR마다 `--tests`로 돌린다.

> 체크 스크립트는 **구조와 목록 불일치만** 잡는다. 통과했다고 룰을 지킨 게 아니다 —
> 표준 라이브러리 사용, 섹션 구성, 승인 정책 등은 리뷰에서 본다.

## 라이선스

[MIT](LICENSE)
