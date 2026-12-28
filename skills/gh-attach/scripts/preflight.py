#!/usr/bin/env python3
"""gh --attach 로 올리기 전에 고정 조건을 점검한다. 표준 라이브러리만. 아무것도 업로드하지 않는다.

사용:
  preflight.py [--body-file FILE] [--pr-review] [--repo OWNER/NAME] [--no-remote] ATTACH...

  ATTACH        gh 에 넘길 값 그대로: 'path' 또는 'path#alt text'
  --body-file   본문 파일. 본문의 로컬 이미지 참조가 첨부 목록과 맞는지 본다 ('-' 이면 건너뛴다)
  --pr-review   gh pr review 에 붙일 때 (더 높은 gh 버전이 필요)
  --repo        gh 명령에 -R 을 쓰면 같은 값을 준다
  --no-remote   push 권한 확인(gh repo view)을 건너뛴다

출력: JSON {"ok", "gh_version", "errors", "warnings", "attach"}. exit 0 통과 / 1 막는 문제 있음.

기준 (2026-12-28 확인):
  버전: --attach 는 gh v2.99.0 (2026-09-01), gh pr review --attach 는 v2.107.0 (2026-12-10) 부터
        https://github.com/cli/cli/releases
  규칙: gh v2.108.0 internal/attachments (userasset.go · flags.go · references.go), gh help issue comment
        확장자 표, 이미지 10MB · 동영상 100MB, 빈 파일 거부, 동영상 alt 불가, 50개까지, 같은 파일(os.SameFile) 두 번 불가,
        '#' 분리 규칙(SplitFileArg), 본문 참조는 Markdown 이미지·링크만 바꾼다 (<img> 는 안 바꾼다)
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

MIN_ATTACH = (2, 99, 0)
MIN_REVIEW = (2, 107, 0)
MAX_FILES = 50
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
VIDEO_EXTS = {".mp4", ".mov", ".webm"}
MAX_BYTES = {"image": 10 * 1024 * 1024, "video": 100 * 1024 * 1024}
PUSH_PERMS = {"ADMIN", "MAINTAIN", "WRITE"}

FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1", re.M | re.S)
# Markdown 이미지·링크 대상: ![a](path "t") · [a](<path with space>) · [id]: path
MD_DEST = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^)\s]+))(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(?:<([^>\n]+)>|(\S+))", re.M)
HTML_IMG = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.I)


def is_local(ref):
    return "://" not in ref and not ref.startswith(("#", "data:", "mailto:"))


def gh_version():
    if not shutil.which("gh"):
        return None, "gh 가 PATH 에 없음. https://github.com/cli/cli#installation"
    try:
        r = subprocess.run(["gh", "--version"], capture_output=True, text=True)
    except OSError as e:
        return None, f"gh 를 실행할 수 없음: {e}"
    m = re.search(r"gh version (\d+)\.(\d+)\.(\d+)", r.stdout)
    if not m:
        return None, f"gh 버전을 읽을 수 없음: {r.stdout.strip()[:80]}"
    return tuple(map(int, m.groups())), None


def exists(p):
    try:
        return os.path.exists(p)
    except (OSError, ValueError):
        return False


def split_file_arg(arg):
    """gh 의 SplitFileArg 와 같다: 인자 전체가 있으면 그대로, 아니면 뒤쪽 '#' 부터 있는 경로를 찾는다."""
    if exists(arg):
        return arg, ""
    i = arg.rfind("#")
    while i > 0:
        if exists(arg[:i]):
            return arg[:i], arg[i + 1:]
        i = arg.rfind("#", 0, i)
    i = arg.rfind("#")
    return (arg[:i], arg[i + 1:]) if i > 0 else (arg, "")


def push_permission(repo):
    cmd = ["gh", "repo", "view", "--json", "viewerPermission", "-q", ".viewerPermission"] + ([repo] if repo else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        return False, None, str(e)
    return r.returncode == 0, r.stdout.strip(), r.stderr.strip()[:200]


def check_file(raw, errors, warnings):
    path_s, alt = split_file_arg(raw)
    item = {"arg": raw, "path": path_s, "alt": alt or None, "kind": None}
    if not path_s:
        errors.append(f"{raw!r}: 경로가 비어 있음")
        return item, None
    try:
        st = os.stat(path_s)
    except (OSError, ValueError) as e:
        hint = " (gh 는 ~ 를 펼치지 않는다. 실제 경로를 쓴다)" if path_s.startswith("~") else ""
        errors.append(f"{path_s}: 파일이 없거나 읽을 수 없음{hint} ({getattr(e, 'strerror', None) or e})")
        return item, None
    if not os.path.isfile(path_s):
        errors.append(f"{path_s}: 일반 파일이 아님")
        return item, None
    ext = os.path.splitext(path_s)[1].lower()
    kind = "image" if ext in IMAGE_EXTS else "video" if ext in VIDEO_EXTS else None
    item["kind"] = kind
    if kind is None:
        errors.append(f"{path_s}: gh 가 받지 않는 형식 ({ext or '확장자 없음'}). "
                      f"가능: {', '.join(sorted(e[1:] for e in IMAGE_EXTS | VIDEO_EXTS))}")
        return item, None
    if st.st_size == 0:
        errors.append(f"{path_s}: 빈 파일")
    elif st.st_size > MAX_BYTES[kind]:
        errors.append(f"{path_s}: {st.st_size / 1024 / 1024:.1f}MB. {'이미지' if kind == 'image' else '동영상'}는 "
                      f"{MAX_BYTES[kind] // 1024 // 1024}MB까지")
    if kind == "video" and alt:
        errors.append(f"{path_s}: 동영상에는 alt text 를 붙일 수 없음 (gh 가 실패한다). '#{alt}' 를 뺀다")
    return item, (st.st_dev, st.st_ino)


def body_refs(text):
    text = FENCE.sub("", text)  # gh 는 코드 블록 안의 참조를 바꾸지 않는다
    md = [a or b for a, b in MD_DEST.findall(text)] + [a or b for a, b in REF_DEF.findall(text)]
    return [unquote(r) for r in md if is_local(r)], [r for r in HTML_IMG.findall(text) if is_local(r)]


def file_id(p):
    try:
        st = os.stat(p)
        return st.st_dev, st.st_ino
    except (OSError, ValueError):
        return None


def check(args):
    errors, warnings = [], []
    ver, err = gh_version()
    need = MIN_REVIEW if args.pr_review else MIN_ATTACH
    if err:
        errors.append(err)
    elif ver < need:
        errors.append(f"gh {'.'.join(map(str, ver))} 은 {'gh pr review ' if args.pr_review else ''}--attach 를 지원하지 않음. "
                      f"{'.'.join(map(str, need))} 이상으로 올린다")

    if not args.attach:
        errors.append("첨부할 파일이 없음")
    if len(args.attach) > MAX_FILES:
        errors.append(f"첨부 {len(args.attach)}개: 한 명령에 {MAX_FILES}개까지. 나눠서 올린다")

    seen, attach = {}, []
    for raw in args.attach:
        item, fid = check_file(raw, errors, warnings)
        attach.append(item)
        if fid is None:
            continue
        if fid in seen:  # gh 는 os.SameFile 로 본다: 하드 링크·대소문자만 다른 경로도 같은 파일
            errors.append(f"{item['path']}: {seen[fid]} 와 같은 파일. 같은 파일은 두 번 첨부할 수 없다")
        seen.setdefault(fid, item["path"])
        item["_id"] = fid

    referenced = set()
    if args.body_file == "-":
        warnings.append("본문이 표준 입력이라 본문 참조는 확인하지 않았다")
    elif args.body_file:
        bf = Path(args.body_file)
        try:
            text = bf.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            errors.append(f"{args.body_file}: 본문 파일을 읽을 수 없음 ({e.strerror or e})")
            text = ""
        md, html = body_refs(text)
        for ref in md:
            # gh 는 본문 경로를 --body-file 위치 기준으로, 없으면 작업 폴더 기준으로 찾는다
            ids = {file_id(bf.parent / ref), file_id(ref)} - {None}
            hit = ids & set(seen)
            if hit:
                referenced |= hit
            elif ref.lower().endswith(tuple(IMAGE_EXTS | VIDEO_EXTS)):
                warnings.append(f"본문의 {ref} 는 첨부 목록에 없음. 업로드되지 않아 깨진 이미지가 된다")
        for ref in html:
            warnings.append(f"본문의 <img src=\"{ref}\"> 는 gh 가 바꾸지 않아 깨진다. ![설명]({ref}) 로 바꾼다")

    for item in attach:
        # 본문이 참조하는 파일은 본문에 쓴 alt 를 그대로 쓴다
        if item["kind"] == "image" and not item["alt"] and item.pop("_id", None) not in referenced:
            warnings.append(f"{item['path']}: alt text 없음. 파일명이 alt 가 된다 ('{item['path']}#설명' 으로 붙인다)")
        item.pop("_id", None)

    if not args.no_remote and not errors:
        ok, perm, err = push_permission(args.repo)
        if not ok:
            errors.append(f"push 권한을 확인할 수 없음: {err or '응답 없음'}")
        elif not perm:
            warnings.append("push 권한이 비어 있음 (GitHub App 토큰 등). gh 가 업로드를 거절할 수 있다")
        elif perm not in PUSH_PERMS:
            errors.append(f"이 레포 권한이 {perm}: 첨부하려면 push 권한(WRITE 이상)이 필요")

    return {"ok": not errors, "gh_version": ".".join(map(str, ver)) if ver else None,
            "errors": errors, "warnings": warnings, "attach": attach}


def main(argv=None):
    ap = argparse.ArgumentParser(description="gh --attach 사전 점검")
    ap.add_argument("attach", nargs="*")
    ap.add_argument("--body-file")
    ap.add_argument("--pr-review", action="store_true")
    ap.add_argument("--repo")
    ap.add_argument("--no-remote", action="store_true")
    args = ap.parse_args(argv)
    result = check(args)
    sys.stdout.reconfigure(errors="backslashreplace")  # UTF-8 이 아닌 파일명도 traceback 없이
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
