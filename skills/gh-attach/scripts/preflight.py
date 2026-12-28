#!/usr/bin/env python3
"""gh --attach 로 올리기 전에 고정 조건을 점검한다. 표준 라이브러리만. 아무것도 업로드하지 않는다.

사용:
  preflight.py [--body-file FILE] [--pr-review] [--repo OWNER/NAME] [--no-remote] ATTACH...

  ATTACH        gh 에 넘길 값 그대로: 'path' 또는 'path#alt text'
  --body-file   본문 파일. 본문의 로컬 이미지 참조가 첨부 목록에 있는지 본다
  --pr-review   gh pr review 에 붙일 때 (더 높은 gh 버전이 필요)
  --no-remote   push 권한 확인(gh repo view)을 건너뛴다

출력: JSON {"ok", "gh_version", "errors", "warnings", "attach"}. exit 0 통과 / 1 막는 문제 있음 / 2 사용 오류.

버전 기준 (2026-12-28 확인, https://github.com/cli/cli/releases):
  --attach 는 gh v2.99.0 (2026-09-01), gh pr review --attach 는 v2.107.0 (2026-12-10) 부터.
한도·형식 (https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli, gh help):
  이미지·동영상만, 한 명령에 50개까지, 같은 파일 두 번 불가, push 권한 필요, 동영상은 alt text 없음.
"""
import argparse
import json
import mimetypes
import re
import shutil
import subprocess
import sys
from pathlib import Path

MIN_ATTACH = (2, 99, 0)
MIN_REVIEW = (2, 107, 0)
MAX_FILES = 50
PUSH_PERMS = {"ADMIN", "MAINTAIN", "WRITE"}
# 본문의 로컬 이미지 참조: ![alt](path) 또는 <img src="path">. URL·앵커는 뺀다.
MD_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.I)


def gh_version():
    if not shutil.which("gh"):
        return None, "gh 가 PATH 에 없음"
    r = subprocess.run(["gh", "--version"], capture_output=True, text=True)
    m = re.search(r"gh version (\d+)\.(\d+)\.(\d+)", r.stdout)
    if not m:
        return None, f"gh 버전을 읽을 수 없음: {r.stdout.strip()[:80]}"
    return tuple(map(int, m.groups())), None


def kind(path):
    t = mimetypes.guess_type(path.name)[0] or ""
    return t.split("/")[0] if t.split("/")[0] in ("image", "video") else None


def local_refs(body):
    refs = MD_IMAGE.findall(body) + HTML_IMAGE.findall(body)
    return [r for r in refs if "://" not in r and not r.startswith(("#", "data:"))]


def push_permission(repo):
    cmd = ["gh", "repo", "view", "--json", "viewerPermission", "-q", ".viewerPermission"] + ([repo] if repo else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout.strip() or None), r.stderr.strip()[:200]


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
        path_s, _, alt = raw.partition("#")
        p = Path(path_s).expanduser()
        item = {"arg": raw, "path": path_s, "alt": alt or None}
        attach.append(item)
        if not p.is_file():
            errors.append(f"{path_s}: 파일이 없음")
            continue
        k = kind(p)
        item["kind"] = k
        if k is None:
            errors.append(f"{path_s}: 이미지·동영상이 아님 (gh 는 이미지와 동영상만 올린다)")
        if k == "video" and alt:
            warnings.append(f"{path_s}: 동영상은 alt text 를 가질 수 없음. '#{alt}' 는 무시된다")
        key = p.resolve()
        if key in seen:
            errors.append(f"{path_s}: {seen[key]} 와 같은 파일. 같은 파일은 두 번 첨부할 수 없다")
        seen.setdefault(key, path_s)

    referenced = set()
    if args.body_file:
        bf = Path(args.body_file)
        if not bf.is_file():
            errors.append(f"{args.body_file}: 본문 파일이 없음")
        else:
            for ref in local_refs(bf.read_text(encoding="utf-8", errors="replace")):
                # gh 는 본문 경로를 --body-file 위치 기준으로, 없으면 작업 폴더 기준으로 찾는다
                hit = [c for c in ((bf.parent / ref).resolve(), Path(ref).resolve()) if c in seen]
                if hit:
                    referenced.add(hit[0])
                else:
                    warnings.append(f"본문의 {ref} 는 첨부 목록에 없음. 업로드되지 않아 깨진 이미지가 된다")
    for item in attach:
        p = Path(item["path"]).expanduser()
        # 본문이 참조하는 파일은 본문에 쓴 alt 를 그대로 쓴다
        if item.get("kind") == "image" and not item["alt"] and p.resolve() not in referenced:
            warnings.append(f"{item['path']}: alt text 없음. 파일명이 alt 가 된다 ('{item['path']}#설명' 으로 붙인다)")

    if not args.no_remote and not errors:
        perm, err = push_permission(args.repo)
        if perm is None:
            errors.append(f"push 권한을 확인할 수 없음: {err or '응답 없음'}")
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
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
