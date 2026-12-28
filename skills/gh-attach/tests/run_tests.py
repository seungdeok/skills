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
  repo) echo "{perm}" ;;
esac
"""


def run(files, args, version="2.108.0", perm="WRITE"):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        bindir = t / "bin"
        bindir.mkdir()
        gh = bindir / "gh"
        gh.write_text(FAKE_GH.format(version=version, perm=perm))
        gh.chmod(0o755)
        for rel, content in files.items():
            p = t / "work" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        (t / "work").mkdir(exist_ok=True)
        env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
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
    ("없는 파일", {}, ["nope.png"], {}, 1, lambda d: has(d["errors"], "파일이 없음")),
    ("이미지·동영상 아님", {"a.txt": "x"}, ["a.txt"], {}, 1, lambda d: has(d["errors"], "이미지·동영상이 아님")),
    ("같은 파일 두 번", {"a.png": PNG}, ["a.png#x", "./a.png#y"], {}, 1, lambda d: has(d["errors"], "두 번")),
    ("51개는 초과", {f"{i}.png": PNG for i in range(51)}, [f"{i}.png#x" for i in range(51)], {}, 1,
     lambda d: has(d["errors"], "50개")),
    ("alt 없음 경고", {"a.png": PNG}, ["a.png"], {}, 0, lambda d: has(d["warnings"], "alt text 없음")),
    ("동영상 alt 경고", {"a.mp4": b"x"}, ["a.mp4#x"], {}, 0, lambda d: has(d["warnings"], "동영상")),
    ("본문 참조가 첨부에 없음", {"a.png": PNG, "b.png": PNG, "body.md": "![a](./a.png) ![b](b.png)"},
     ["--body-file", "body.md", "a.png"], {}, 0, lambda d: has(d["warnings"], "b.png") and not has(d["warnings"], "alt")),
    ("본문 경로는 본문 파일 기준", {"docs/a.png": PNG, "docs/body.md": "![a](a.png)"},
     ["--body-file", "docs/body.md", "docs/a.png"], {}, 0, lambda d: not d["warnings"]),
    ("본문의 URL 이미지는 무시", {"a.png": PNG, "body.md": "![x](https://e.com/x.png) <img src=\"https://e.com/y.png\">"},
     ["--body-file", "body.md", "a.png#x"], {}, 0, lambda d: not d["warnings"]),
    ("push 권한 없음", {"a.png": PNG}, ["a.png#x"], {"perm": "READ"}, 1, lambda d: has(d["errors"], "push 권한")),
    ("권한 확인 실패", {"a.png": PNG}, ["a.png#x"], {"perm": ""}, 1, lambda d: has(d["errors"], "확인할 수 없음")),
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
