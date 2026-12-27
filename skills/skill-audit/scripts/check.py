#!/usr/bin/env python3
"""skill-audit 결정적 검사 + 등급 계산. 표준 라이브러리만.

사용:
  check.py <스킬 폴더 | SKILL.md | 스킬들이 든 폴더>... [--json] [--semantic FILE] [--fail-on blocker|major]

  --semantic FILE  모델이 판정한 의미 지적 JSON 목록을 합쳐 등급을 다시 낸다.
                   [{"skill": "<name>", "id": "T1", "severity": "MAJOR", "message": "..."}]
  --fail-on        이 심각도 이상 지적이 있으면 exit 1 (기본 blocker)

exit: 0 통과 / 1 --fail-on 이상 지적 있음 / 2 사용·입력 오류 (경로, 읽기, frontmatter, --semantic)
      스킬 하나의 입력 오류는 그 스킬의 error 로 남기고 나머지를 계속 검사한 뒤 exit 2.
등급: BLOCKER 하나면 F, 아니면 MAJOR 개수로 S(0) / A(1-2) / B(3-4) / C(5+). MINOR는 등급에 넣지 않는다.
항목 정의는 ../references/rubric.md.
"""
import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

SEVERITY = {"MINOR": 0, "MAJOR": 1, "BLOCKER": 2}
RESERVED = ("anthropic", "claude")
XML_TAG = re.compile(r"</?[^\W\d][^<>]*>")
# _template/SKILL.md 를 복사하고 안 바꾼 줄. 줄 전체가 같을 때만 잡는다 (본문 속 같은 단어는 무시).
PLACEHOLDER_LINES = {
    "# skill-name",
    "- 이 스킬이 필요한 상황",
    "- 쓰지 말아야 할 상황 (다른 스킬/도구가 더 맞는 경우)",
    "1. 첫 단계 — 완료 조건: 무엇이 확인되면 다음으로 넘어가는가",
    "2. 두 번째 단계 — 완료 조건: ...",
    "- 결과가 맞았는지 확인하는 구체적인 방법 (스크립트 실행, 출력 비교 등)",
}
PLACEHOLDER_NAME = "skill-name"
PLACEHOLDER_DESC = "무엇을 하는 스킬인지"
# _template/evals/cases.json 의 값. 사례 하나라도 이 값이 그대로면 placeholder.
PLACEHOLDER_QUERIES = {
    "사용자가 실제로 칠 법한 문장",
    "다른 표현으로 같은 일을 시키는 문장",
    "이 스킬을 쓰면 안 되는 비슷한 요청 (부정 사례)",
}
PLACEHOLDER_BEHAVIOR = re.compile(r"^관찰 가능한 기대 동작 \d+$")
TOC_LINE = re.compile(r"^(?:#+\s*|\*\*)?(?:\d+\.\s*)?(목차|차례|contents|table of contents|index)(?:\*\*)?:?\s*$", re.I)
INLINE_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_LINK = re.compile(r"^\s*\[(?!\^)[^\]]+\]:\s*<?([^\s>]+)>?", re.M)  # [^1]: 각주는 링크 아님
# 링크로 보지 않을 구간: 코드 펜스(들여쓰기·4-backtick 포함), HTML 주석, 인라인 코드
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1", re.M | re.S)
# 인라인 코드와 HTML 주석은 한 번에 왼쪽부터 지운다 (먼저 열린 쪽이 이긴다). 길이가 같은 backtick 끼리만, \` 는 글자.
CODE_OR_COMMENT = re.compile(r"(?<![`\\])(`+)(?!`)[^\n]*?(?<!`)\1(?!`)|<!--.*?-->", re.S)
QUOTED = re.compile(r"""^("(?:\\.|[^"\\])*"|'(?:''|[^'])*')(?:\s+#.*)?$""")
REF_MAX_LINES = 100
RESOURCE_DIRS = ("scripts", "references")
SKIP_PARTS = {"node_modules", "venv", "__pycache__"}


class InputError(Exception):
    pass


def read(p):
    """BOM 허용, 깨진 바이트는 치환. 읽을 수 없으면 InputError."""
    try:
        return p.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        raise InputError(f"{p}: 읽을 수 없음 ({e.strerror or e})")


def is_utf8(p):
    try:
        p.read_bytes().decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fm, key = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            return {k: v.strip() for k, v in fm.items()}
        if key and (line.startswith(" ") or not line.strip()):
            fm[key] += " " + line.strip()
            continue
        m = re.match(r"^([\w-]+):\s*(.*)$", line)
        if not m:
            key = None
            continue
        key, val = m.group(1), m.group(2).strip()
        q = QUOTED.match(val)
        if q:  # 따옴표 값 뒤 주석은 버린다. 이스케이프된 따옴표(\" · '')는 값의 일부
            val = q.group(1)[1:-1]
        elif val[:1] in ("'", '"'):
            val = val.strip("\"'")
        else:
            val = re.sub(r"\s+#.*$", "", val)  # YAML 줄 끝 주석
        fm[key] = "" if val in ("|", ">", "|-", ">-") else val
    return None


def template_cases(path):
    """템플릿 값이 남은 사례 번호(1부터). 파일이 없거나 JSON이 아니면 빈 목록 (형식은 여기서 보지 않는다)."""
    if not is_regular(path):
        return []
    try:
        data = json.loads(read(path))
    except (ValueError, RecursionError):
        return []
    if not isinstance(data, list):
        return []
    left = []
    for i, c in enumerate(data, 1):
        if not isinstance(c, dict):
            continue
        behaviors = c.get("expected_behavior") if isinstance(c.get("expected_behavior"), list) else []
        q = c.get("query")
        if ((isinstance(q, str) and q in PLACEHOLDER_QUERIES)
                or (isinstance(c.get("skills"), list) and PLACEHOLDER_NAME in c["skills"])
                or any(isinstance(b, str) and PLACEHOLDER_BEHAVIOR.match(b.strip()) for b in behaviors)):
            left.append(i)
    return left


def is_regular(p):
    """일반 파일인가. 없거나 깨진 링크면 False, 권한 등으로 확인할 수 없으면 OSError.
    Path.is_file() 은 3.14부터 권한 오류를 False 로 삼키므로 쓰지 않는다."""
    try:
        return stat.S_ISREG(p.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def files_under(base):
    """숨김·벤더 폴더, 깨진 링크를 뺀 일반 파일. 읽을 수 없는 폴더는 InputError."""
    def fail(e):
        raise InputError(f"{e.filename}: 읽을 수 없음 ({e.strerror or e})")
    out = []
    for root, dirs, names in os.walk(base, onerror=fail):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_PARTS)
        for n in sorted(names):
            f = Path(root) / n
            try:
                if not n.startswith(".") and is_regular(f):
                    out.append(f)
            except OSError as e:
                fail(e)
    return out


def links(text):
    text = CODE_OR_COMMENT.sub("", FENCE.sub("", text))
    return INLINE_LINK.findall(text) + REF_LINK.findall(text)


def mentioned(f, skill_dir, corpus):
    rel = f.relative_to(skill_dir).as_posix()
    if rel in corpus:
        return True
    # 폴더 자체를 언급한 경우 (`scripts/lib/` 처럼 뒤에 파일명이 붙지 않은 것만)
    if f.parent != skill_dir:
        d = re.escape(f.parent.relative_to(skill_dir).as_posix() + "/")
        if re.search(rf"(?<![\w/-]){d}(?![\w.-])", corpus):
            return True
    names = {f.name} | ({f.stem} if f.suffix == ".py" else set())
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", corpus) for n in names)


def shell_check(f, head):
    """shebang 이 bash/sh 이거나 없을 때만 bash -n. 다른 셸은 건너뛴다."""
    if head.startswith("#!") and not re.search(r"\b(ba)?sh\b", head):
        return None
    if not shutil.which("bash"):
        return None
    r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
    return r.stderr.strip()[:120] if r.returncode else None


def audit(skill_dir):
    findings = []

    def add(fid, sev, msg, file="SKILL.md"):
        findings.append({"id": fid, "severity": sev, "message": msg, "file": file})

    md = skill_dir / "SKILL.md"
    text = read(md)
    if not is_utf8(md):
        add("R9", "MINOR", "UTF-8이 아님. 깨진 글자를 치환해 검사했다")
    fm = frontmatter(text)
    if fm is None:
        raise InputError(f"{md}: frontmatter 없음 또는 닫히지 않음 — skills-lint로 형식부터 고친다")
    name, desc = fm.get("name", ""), fm.get("description", "")

    hits = sorted(l.strip() for l in text.splitlines() if l.strip() in PLACEHOLDER_LINES)
    if name == PLACEHOLDER_NAME:
        hits.insert(0, f"name: {PLACEHOLDER_NAME}")
    if desc.startswith(PLACEHOLDER_DESC):
        hits.insert(0, "description 템플릿 문장")
    if hits:
        add("R1", "BLOCKER", f"템플릿 placeholder 잔존: {hits}")
    left = template_cases(skill_dir / "evals" / "cases.json")
    if left:
        add("R1", "BLOCKER", f"템플릿 평가 사례가 남아 있음: {left}번째 사례", "evals/cases.json")
    if any(w in name.lower() for w in RESERVED):
        add("R4", "BLOCKER", f"name에 예약어 {RESERVED}")
    if XML_TAG.search(name) or XML_TAG.search(desc):
        add("R5", "BLOCKER", "name/description에 XML 태그")

    ref_dir = skill_dir / "references"
    refs = [p for p in files_under(ref_dir) if p.suffix.lower() == ".md"] if ref_dir.is_dir() else []
    for ref in refs:
        rel = ref.relative_to(skill_dir).as_posix()
        body = read(ref)
        for target in links(body):
            if "://" in target or target.startswith(("#", "mailto:")) or not target.lower().endswith(".md"):
                continue
            dest = (ref.parent / target).resolve()
            if dest in (md.resolve(), ref.resolve()) or skill_dir.resolve() not in dest.parents or not dest.is_file():
                continue
            add("R2", "MAJOR", f"reference가 다른 문서({target})로 이어진다. SKILL.md에서 바로 링크한다", rel)
        lines = body.splitlines()
        if len(lines) > REF_MAX_LINES:
            head = lines[:40]
            if not any(TOC_LINE.match(l.strip()) for l in head) and sum("](#" in l for l in head) < 3:
                add("R3", "MAJOR", f"{len(lines)}줄인데 맨 위(40줄 안)에 목차 없음", rel)

    resources = [f for d in RESOURCE_DIRS if (skill_dir / d).is_dir() for f in files_under(skill_dir / d)]
    texts = {}  # 파일마다 한 번만 읽는다 (R7 이 파일 수에 대해 이차로 읽지 않게)
    for f in resources:
        rel = f.relative_to(skill_dir).as_posix()
        if f.suffix in (".py", ".sh", ".md"):
            texts[f] = read(f)
        if f.suffix == ".py":
            try:
                compile(f.read_bytes(), rel, "exec")  # bytes: coding cookie·BOM 처리
            except SyntaxError as e:
                add("R6", "BLOCKER", f"파이썬 문법 오류: {e.msg} (줄 {e.lineno})", rel)
            except (ValueError, RecursionError) as e:
                add("R6", "BLOCKER", f"파이썬 파일을 컴파일할 수 없음: {type(e).__name__} {e}"[:200], rel)
        elif f.suffix == ".sh":
            err = shell_check(f, texts[f].split("\n", 1)[0])
            if err:
                add("R6", "BLOCKER", f"셸 문법 오류: {err}", rel)

    # R7: SKILL.md · references · 다른 스크립트 어디에도 언급되지 않는 번들 파일.
    # 전체를 한 번 묶어 찾고, 자기 자신에서만 언급될 수 있을 때만 자기를 뺀 묶음으로 다시 본다.
    corpus = "\n".join([text, *texts.values()])
    for f in resources:
        if f.name == "__init__.py":
            continue
        own = texts.get(f, "")
        if mentioned(f, skill_dir, corpus) and not mentioned(f, skill_dir, own):
            continue
        if not mentioned(f, skill_dir, "\n".join([text, *(t for o, t in texts.items() if o != f)])):
            add("R7", "MINOR", "어디서도 언급하지 않는 번들 파일 (안 읽히면 뺀다)", f.relative_to(skill_dir).as_posix())
    return name or skill_dir.name, findings


def grade(findings):
    if any(f["severity"] == "BLOCKER" for f in findings):
        return "F"
    major = sum(f["severity"] == "MAJOR" for f in findings)
    return "S" if major == 0 else "A" if major <= 2 else "B" if major <= 4 else "C"


def has_skill(d):
    """SKILL.md 가 있는 폴더인가. 읽을 수 없는 폴더는 스킬로 넘겨 audit 이 그 스킬의 error 로 남기게 한다."""
    try:
        return is_regular(d / "SKILL.md")
    except OSError:
        return True


def collect(paths):
    dirs = []
    for p in map(Path, paths):
        if p.name == "SKILL.md" and p.is_file():
            dirs.append(p.parent)
        elif not p.is_dir():
            raise InputError(f"{p}: 스킬 폴더가 아님")
        elif has_skill(p):
            dirs.append(p)
        else:
            # 여러 스킬이 든 폴더. _로 시작하는 폴더(_template 등)는 뺀다.
            found = sorted(d for d in p.iterdir() if d.is_dir() and not d.name.startswith("_") and has_skill(d))
            if not found:
                raise InputError(f"{p}: 스킬(SKILL.md)이 없음")
            dirs += found
    return dirs


def load_semantic(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except RecursionError:
        raise InputError("--semantic: JSON이 너무 깊게 중첩됨")
    except (OSError, ValueError) as e:
        raise InputError(f"--semantic: 읽을 수 없음 ({e})")
    if not isinstance(data, list):
        raise InputError("--semantic: JSON 목록이어야 함")
    for i, s in enumerate(data):
        if not isinstance(s, dict) or not all(isinstance(s.get(k), str) and s.get(k) for k in ("skill", "id", "severity", "message")):
            raise InputError(f"--semantic[{i}]: skill·id·severity·message 문자열 필수")
        if s["severity"] not in SEVERITY:
            raise InputError(f"--semantic[{i}]: 알 수 없는 severity {s['severity']!r}")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description="스킬 결정적 검사와 등급")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--semantic")
    ap.add_argument("--fail-on", choices=("blocker", "major"), default="blocker")
    args = ap.parse_args(argv)

    try:
        semantic = load_semantic(args.semantic) if args.semantic else []
        results = []
        try:
            dirs = collect(args.paths)
        except OSError as e:
            raise InputError(f"{e.filename}: 읽을 수 없음 ({e.strerror or e})")
        for d in dirs:
            try:
                name, findings = audit(d)
                results.append({"skill": name, "path": str(d), "findings": findings})
            except (InputError, OSError) as e:  # 한 스킬이 망가져도 나머지는 검사한다
                msg = str(e) if isinstance(e, InputError) else f"{e.filename}: 읽을 수 없음 ({e.strerror or e})"
                results.append({"skill": d.name, "path": str(d), "findings": [], "error": msg})
        known = {r["skill"] for r in results}
        unknown = sorted({s["skill"] for s in semantic} - known)
        if unknown:
            raise InputError(f"--semantic: 검사 대상에 없는 스킬 {unknown} (검사 대상: {sorted(known)})")
    except InputError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 2

    for r in results:
        r["findings"] += [{**s, "file": "SKILL.md"} for s in semantic if s["skill"] == r["skill"]]
        r["grade"] = None if "error" in r else grade(r["findings"])

    if args.json:
        print(json.dumps({"skills": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if "error" in r:
                print(f"{r['skill']}: 오류 — {r['error']}")
                continue
            print(f"{r['skill']}: {r['grade']}")
            for f in r["findings"]:
                print(f"  [{f['severity']}] {f['id']} {f['file']}: {f['message']}")

    errors = [r for r in results if "error" in r]
    for r in errors:
        print(f"오류: {r['error']}", file=sys.stderr)
    if errors:
        return 2
    threshold = SEVERITY[args.fail_on.upper()]
    failed = any(SEVERITY[f["severity"]] >= threshold for r in results for f in r["findings"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
