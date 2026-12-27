# 기여 룰

1. 작성 룰은 [CLAUDE.md](CLAUDE.md)를 따른다.
2. PR 전에 `python3 scripts/check_repo.py --tests`와 `python3 scripts/test_check_repo.py`를 통과시킨다. CI도 같은 명령을 돌린다.
3. 한 PR에 한 스킬. 스킬 추가·제거 PR은 README / marketplace.json / skills.sh.json을 함께 바꾼다.
4. 사용자에게 보이는 변경은 `CHANGELOG.md`의 `[Unreleased]`에 적는다.
5. 이미 공개된 스킬 폴더명은 바꾸지 않는다. 설치 경로가 깨진다.
6. 개인 경로, 이메일, API 키·토큰을 커밋하지 않는다. 예시가 필요하면 `example.com`, `/path/to/` 를 쓴다.
7. 버그 수정 PR에는 그 버그를 잡는 회귀 테스트를 `tests/run_tests.py`에 추가한다.
8. 서드파티 스킬은 복사해 오지 않는다. README에 링크만 건다.
9. 리뷰어는 체크 스크립트가 보지 않는 항목(CLAUDE.md ❌ 표시)을 확인한다.
