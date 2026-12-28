# Changelog

스킬 추가·변경·지원 종료를 기록한다. 형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/).

## [Unreleased]

### Added
- 레포 뼈대: `skills/_template`, 작성 룰(CLAUDE.md), PR 룰(CONTRIBUTING.md)
- Claude Code 플러그인(`seungdeok@skills`)과 skills.sh 설치 설정
- `scripts/check_repo.py` 정합성 검사와 CI (README.en.md 스킬 표도 검사)
- README.en.md, LICENSE(MIT), CHANGELOG.md
- README "함께 쓰는 스킬" · "자주 쓰는 스킬" 섹션, `scripts/setup-external.sh` 외부 스킬·플러그인 설치 스크립트
- CLAUDE.md 룰 14–19 (references 깊이·목차, name 예약어, XML 태그 금지 등), check_repo.py가 룰 16·17 검사, `scripts/test_check_repo.py` 회귀 테스트
- `skill-audit` 스킬: 결정적 검사 + 의미 판정으로 S/A/B/C/F 등급, CI에서 `--fail-on major`
- `_template/evals/cases.json` 평가 사례 틀, skill-audit R1이 남은 템플릿 사례를 잡음
- skill-audit R9: UTF-8이 아닌 SKILL.md 경고
- `gh-attach` 스킬: gh `--attach`(v2.99.0+)로 이슈·PR·댓글에 이미지·동영상 첨부, 사전 점검 스크립트

### Changed
- README "함께 쓰는 스킬" · "자주 쓰는 스킬"을 "외부 스킬" 하나로 합침. 이 레포 스킬과 맞물리는 항목만 표에 표시

### Fixed
- skill-audit R2가 인라인 코드·들여쓴 펜스·HTML 주석·각주 속 링크를 잡던 오탐, 따옴표 값 뒤 YAML 주석이 R4·R5에 걸리던 오탐
- skill-audit가 읽을 수 없는 파일·폴더를 건너뛰거나 R6로 보던 것을 입력 오류(exit 2)로, 깊은 JSON traceback 제거, R7을 파일 수에 선형으로
