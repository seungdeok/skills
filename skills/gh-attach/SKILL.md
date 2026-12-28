---
name: gh-attach
description: GitHub CLI(gh)의 --attach 로 이슈·PR·댓글·PR 리뷰에 로컬 이미지·동영상(스크린샷, 녹화)을 올린다. 버전·파일·push 권한을 스크립트로 먼저 점검하고, 오래된 gh 면 이미지를 커밋하는 우회 대신 업그레이드를 안내한다. "스크린샷 이슈에 올려줘", "PR 본문에 before/after 이미지 넣어줘", "댓글에 녹화 영상 첨부", "attach screenshot to PR", "gh로 이미지 업로드" 같은 요청에 쓴다. README·문서처럼 레포 파일에 이미지를 넣는 일에는 쓰지 않는다.
---

# gh-attach

## 언제 쓰나
- 로컬 이미지·동영상을 GitHub 이슈, PR, 댓글, PR 리뷰 본문에 넣을 때
- 쓰지 않을 때: README·docs 같은 레포 파일에 이미지를 넣을 때 (상대 경로 마크다운으로 커밋한다)
- 지원: github.com · GitHub Enterprise Cloud. GitHub Enterprise Server 는 안 된다

## 단계별 완료 조건
1. **사전 점검** — 첨부할 값 그대로 스크립트를 돌린다:
   ```bash
   python3 <이 스킬 경로>/scripts/preflight.py [--body-file 본문.md] [--pr-review] [--repo OWNER/NAME] 'shots/a.png#설명' ...
   ```
   gh 명령에 `-R` 을 쓸 거면 같은 값을 `--repo` 로 준다.
   완료 조건: JSON 을 받았다. `ok: false` 면 `errors` 를 사용자에게 보여주고 멈춘다.
   - gh 버전이 낮다는 오류면 업그레이드 명령을 안내한다 (`brew upgrade gh`, 다른 설치는 https://github.com/cli/cli#installation).
     이미지를 레포에 커밋하거나 외부 호스팅에 올리는 우회를 제안하지 않는다 — 레포 기록에 남고, 공개 레포면 그대로 노출된다.
   - `warnings` 는 고칠지 사용자에게 묻는다 (alt text 없음, 본문이 참조하는데 첨부 목록에 없는 이미지 등).
2. **명령 구성** — 파일마다 `--attach` 를 반복한다. 이미지에는 `#` 뒤에 alt text 를 붙인다 (동영상은 붙이지 않는다).
   - 본문에 `![..](./a.png)` 처럼 첨부 파일을 참조하면 gh 가 그 자리를 업로드 URL 로 바꾼다. 참조가 없으면 본문 끝에 붙는다.
   - `--body-file` 안의 경로는 그 파일 위치 기준이다 (없으면 작업 폴더 기준).
   - 한 명령에 50개까지, 같은 파일은 한 번만. `--web`, `gh pr create --dry-run` 과는 같이 못 쓴다.
   - 리뷰: `gh pr review N --comment -b "..." --attach ...` 처럼 `--approve` / `--comment` / `--request-changes` 중 하나를 준다.
     승인(`--approve`)·변경 요청이면 승인 단계에서 그 사실을 따로 밝힌다.
   완료 조건: 실행할 명령 전체를 만들었다.
3. **승인 후 실행** — 명령을 보여주고 승인을 받은 뒤 실행한다. 업로드는 외부 전송이고 되돌리기 어렵다.
   완료 조건: gh 가 돌려준 URL 을 보고했다 (`pr review` 는 URL 을 주지 않으니 `--json reviews` 로 확인해 보고한다).
   - 실패하면 다시 돌리지 않는다. gh 는 첫 업로드 실패에서 멈추지만, 그 전에 올라간 파일로 이슈·PR·댓글을 이미 만들었을 수 있다.
     아래 검증 명령으로 무엇이 생겼는지 먼저 보고, 사용자와 정한 뒤 고친다 (본문은 `issue/pr edit`, 댓글은 `comment --edit-last`. 리뷰는 수정 명령이 없다).

## 검증 방법
- 본문에 로컬 경로(`./a.png`)가 남지 않고 업로드 URL 이 들어갔는지 본다:
  이슈 `gh issue view N --json body,comments` · PR 본문 `gh pr view N --json body` · PR 댓글 `--json comments` · 리뷰 `--json reviews`
- 스크립트를 고쳤으면 `python3 tests/run_tests.py`

## 하지 말 것
- 승인 없이 업로드하지 않는다
- 오래된 gh 에서 이미지 커밋·외부 호스팅으로 우회하지 않는다
- 버전 기준을 기억으로 판단하지 않는다 — `preflight.py` 출력만 쓴다
