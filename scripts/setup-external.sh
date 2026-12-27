#!/usr/bin/env bash
# README "함께 쓰는 스킬" · "자주 쓰는 스킬"을 전역(user scope)으로 설치한다.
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

# 플러그인. marketplace add 는 이미 추가된 경우 실패하므로 무시하고, 실제 실패는 install 에서 드러난다.
PLUGINS=(
  "cursor/plugins pstack@cursor-plugins"
  "coreyhaines31/marketingskills marketing-skills@marketingskills"
)
for p in "${PLUGINS[@]}"; do
  read -r source id <<<"$p"
  claude plugin marketplace add "$source" --scope user || true
  claude plugin install "$id" --scope user
done
