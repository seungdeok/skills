#!/usr/bin/env python3
"""gh-attach scripts/preflight.py 회귀 테스트. 표준 라이브러리만. 가짜 gh 를 PATH 앞에 둬서 네트워크 없이 돈다."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PREFLIGHT = Path(__file__).resolve().parent.parent / "scripts" / "preflight.py"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
FAKE_GH = """#!/bin/sh
case "$1" in
  --version) echo "gh version {version} (2026-01-01)" ;;
  repo) if [ "{perm}" = FAIL ]; then echo "no git remotes found" >&2; exit 1; fi; echo "{perm}" ;;
esac
"""


def run(files, args, version="2.108.0", perm="WRITE", setup=None):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        bindir = t / "bin"
        bindir.mkdir()
        if version:
            gh = bindir / "gh"
            gh.write_text(FAKE_GH.format(version=version, perm=perm))
            gh.chmod(0o755)
        for rel, content in files.items():
            p = t / "work" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, int):  # 크기만 필요한 큰 파일은 sparse 로
                with open(p, "wb") as fh:
                    fh.truncate(content)
            else:
                p.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        (t / "work").mkdir(exist_ok=True)
        if setup:
            setup(t / "work")
        # PATH 에는 가짜 gh 폴더만 둔다 (CI 러너의 /usr/bin/gh 가 끼어들지 않게). python 은 절대 경로로 부른다
        env = {**os.environ, "PATH": str(bindir)}
        r = subprocess.run([sys.executable, str(PREFLIGHT), *args], cwd=t / "work", env=env, capture_output=True, text=True)
        if "Traceback" in r.stderr:
            raise SystemExit(f"preflight crashed:\n{r.stderr}")
        return r.returncode, json.loads(r.stdout)


def has(msgs, word):
    return any(word in m for m in msgs)


CASES = [
    # (설명, files, args, kwargs, 기대 exit, 검사 함수)
    ("정상", {"a.png": PNG}, ["a.png#설명"], {}, 0, lambda d: not d["errors"] and not d["warnings"]),
    ("gh 낮음 → 업그레이드", {"a.png": PNG}, ["a.png#x"], {"version": "2.7.0"}, 1, lambda d: has(d["errors"], "2.99.0")),
    ("경계: 2.99.0 은 통과", {"a.png": PNG}, ["a.png#x"], {"version": "2.99.0"}, 0, lambda d: not d["errors"]),
    ("pr review 는 2.107.0 필요", {"a.png": PNG}, ["--pr-review", "a.png#x"], {"version": "2.106.9"}, 1,
     lambda d: has(d["errors"], "2.107.0")),
    ("pr review 2.107.0 통과", {"a.png": PNG}, ["--pr-review", "a.png#x"], {"version": "2.107.0"}, 0, lambda d: not d["errors"]),
    ("없는 파일", {}, ["nope.png"], {}, 1, lambda d: has(d["errors"], "파일이 없거나")),
    ("gh 가 받지 않는 형식", {"a.txt": "x"}, ["a.txt"], {}, 1, lambda d: has(d["errors"], "받지 않는 형식")),
    ("heic · bmp 는 거절", {"a.heic": PNG, "b.bmp": PNG}, ["a.heic#x", "b.bmp#x"], {}, 1,
     lambda d: sum("받지 않는 형식" in e for e in d["errors"]) == 2),
    ("webp · 대문자 확장자는 통과", {"a.webp": PNG, "B.PNG": PNG}, ["a.webp#x", "B.PNG#y"], {}, 0, lambda d: not d["errors"]),
    ("빈 파일 거절", {"a.png": b""}, ["a.png#x"], {}, 1, lambda d: has(d["errors"], "빈 파일")),
    ("이미지 10MB 초과", {"a.png": 10 * 1024 * 1024 + 1}, ["a.png#x"], {}, 1, lambda d: has(d["errors"], "10MB")),
    ("동영상 50MB 는 통과", {"a.mp4": 50 * 1024 * 1024}, ["a.mp4"], {}, 0, lambda d: not d["errors"]),
    ("경로에 # 이 든 파일", {"bug#12.png": PNG}, ["bug#12.png#설명"], {}, 0,
     lambda d: not d["errors"] and d["attach"][0]["path"] == "bug#12.png" and d["attach"][0]["alt"] == "설명"),
    ("인자 전체가 파일이면 # 을 나누지 않음", {"bug#12.png": PNG}, ["bug#12.png"], {}, 0,
     lambda d: d["attach"][0]["path"] == "bug#12.png" and d["attach"][0]["alt"] is None),
    ("alt 안의 # 은 유지", {"a.png": PNG}, ["a.png#이슈 #3 화면"], {}, 0, lambda d: d["attach"][0]["alt"] == "이슈 #3 화면"),
    ("~ 는 펼치지 않음", {}, ["~/x.png#x"], {}, 1, lambda d: has(d["errors"], "~")),
    ("존재하지 않는 사용자 ~ 도 traceback 없음", {}, ["~nouser/x.png"], {}, 1, lambda d: has(d["errors"], "파일이 없거나")),
    ("너무 긴 파일명도 traceback 없음", {}, ["x" * 300 + ".png"], {}, 1, lambda d: has(d["errors"], "파일이 없거나")),
    ("UTF-8 아닌 파일명도 traceback 없음", {}, [os.fsdecode(b"bad\xff.png")], {}, 1, lambda d: has(d["errors"], "파일이 없거나")),
    ("폴더는 거절", {"d/a.png": PNG}, ["d"], {}, 1, lambda d: has(d["errors"], "일반 파일이 아님")),
    ("같은 파일 두 번", {"a.png": PNG}, ["a.png#x", "./a.png#y"], {}, 1, lambda d: has(d["errors"], "두 번")),
    ("하드 링크도 같은 파일", {"a.png": PNG}, ["a.png#x", "h.png#y"], {"setup": lambda w: os.link(w / "a.png", w / "h.png")}, 1,
     lambda d: has(d["errors"], "두 번")),
    ("51개는 초과", {f"{i}.png": PNG for i in range(51)}, [f"{i}.png#x" for i in range(51)], {}, 1,
     lambda d: has(d["errors"], "50개")),
    ("alt 없음 경고", {"a.png": PNG}, ["a.png"], {}, 0, lambda d: has(d["warnings"], "alt text 없음")),
    ("동영상 alt 는 오류 (gh 가 실패)", {"a.mp4": b"x"}, ["a.mp4#x"], {}, 1, lambda d: has(d["errors"], "동영상")),
    ("동영상은 alt 없어도 경고 없음", {"a.mp4": b"x"}, ["a.mp4"], {}, 0, lambda d: not d["warnings"]),
    ("본문 참조가 첨부에 없음", {"a.png": PNG, "b.png": PNG, "body.md": "![a](./a.png) ![b](b.png)"},
     ["--body-file", "body.md", "a.png"], {}, 0, lambda d: has(d["warnings"], "b.png") and not has(d["warnings"], "alt")),
    ("본문 경로는 본문 파일 기준", {"docs/a.png": PNG, "docs/body.md": "![a](a.png)"},
     ["--body-file", "docs/body.md", "docs/a.png"], {}, 0, lambda d: not d["warnings"]),
    ("<img> 는 첨부해도 깨진다고 경고", {"a.png": PNG, "body.md": '<img src="a.png">'},
     ["--body-file", "body.md", "a.png#x"], {}, 0, lambda d: has(d["warnings"], "<img")),
    ("reference-style 정의도 참조로 인정", {"a.png": PNG, "body.md": "![a][s]\n\n[s]: ./a.png\n"},
     ["--body-file", "body.md", "a.png"], {}, 0, lambda d: not d["warnings"]),
    ("코드 블록 속 경로는 무시", {"a.png": PNG, "body.md": "```\n![b](b.png)\n```\n![a](a.png)\n"},
     ["--body-file", "body.md", "a.png"], {}, 0, lambda d: not d["warnings"]),
    ("공백 경로 <..> · %20", {"my shot.png": PNG, "body.md": "![a](<my shot.png>) ![b](my%20shot.png)"},
     ["--body-file", "body.md", "my shot.png"], {}, 0, lambda d: not d["warnings"]),
    ("본문이 - 이면 참조 확인 생략", {"a.png": PNG}, ["--body-file", "-", "a.png#x"], {}, 0,
     lambda d: not d["errors"] and has(d["warnings"], "표준 입력")),
    ("읽을 수 없는 본문은 오류 (traceback 없음)", {"a.png": PNG, "body.md": "x"}, ["--body-file", "body.md", "a.png#x"],
     {"setup": lambda w: (w / "body.md").chmod(0)}, 1, lambda d: os.geteuid() == 0 or has(d["errors"], "본문 파일")),
    ("본문의 URL 이미지는 무시", {"a.png": PNG, "body.md": "![x](https://e.com/x.png) <img src=\"https://e.com/y.png\">"},
     ["--body-file", "body.md", "a.png#x"], {}, 0, lambda d: not d["warnings"]),
    ("push 권한 없음", {"a.png": PNG}, ["a.png#x"], {"perm": "READ"}, 1, lambda d: has(d["errors"], "push 권한")),
    ("권한이 비면 경고만 (App 토큰)", {"a.png": PNG}, ["a.png#x"], {"perm": ""}, 0, lambda d: has(d["warnings"], "비어 있음")),
    ("권한 확인 실패", {"a.png": PNG}, ["a.png#x"], {"perm": "FAIL"}, 1, lambda d: has(d["errors"], "확인할 수 없음")),
    ("gh 없음", {"a.png": PNG}, ["a.png#x"], {"version": None}, 1, lambda d: has(d["errors"], "PATH")),
    ("--no-remote 는 권한 확인 생략", {"a.png": PNG}, ["--no-remote", "a.png#x"], {"perm": "READ"}, 0, lambda d: not d["errors"]),
    ("첨부 없음", {}, [], {}, 1, lambda d: has(d["errors"], "첨부할 파일이 없음")),
]


def main():
    failed = 0
    for label, files, args, kw, exp_code, pred in CASES:
        code, data = run(files, args, **kw)
        ok = code == exp_code and pred(data)
        print(f"{'ok  ' if ok else 'FAIL'} {label} (exit {code})" + ("" if ok else f" {data}"))
        failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
