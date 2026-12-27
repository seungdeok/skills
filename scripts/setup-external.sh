#!/usr/bin/env bash
# README "함께 쓰는 스킬" · "자주 쓰는 스킬" 중 skills CLI로 설치하는 것만 전역 설치한다.
# 플러그인(pstack, marketing-skills 등)은 여기서 설치할 수 없다 — README "플러그인 설정" 참고.
# 목록을 바꾸면 README.md · README.en.md도 같이 바꾼다 (check_repo.py가 검사).
set -euo pipefail

SILBAL_SKILLS=(
  skills-lint
  codex-review
  pr-review-lite
  into
  improve-token-efficiency
  ai-readiness-cartography
  chief-of-staff-lite
  chief-recap
)

for s in "${SILBAL_SKILLS[@]}"; do
  npx -y skills add jha0313/skills_repo --skill "$s" -g -y
done

# 스킬만 설치한다. MCP 서버까지 원하면 플러그인(cloudflare@cloudflare)으로 설치한다.
npx -y skills add cloudflare/skills -g -y
