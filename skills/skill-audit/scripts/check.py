#!/usr/bin/env python3
"""skill-audit 결정적 검사 + 등급 계산. 표준 라이브러리만.

사용:
  check.py <스킬 폴더 또는 스킬들이 든 폴더>... [--json] [--semantic FILE] [--fail-on blocker|major]

  --semantic FILE  모델이 판정한 의미 지적 JSON 목록을 합쳐 등급을 다시 낸다.
                   [{"skill": "<name>", "id": "T1", "severity": "MAJOR", "message": "..."}]
  --fail-on        이 심각도 이상 지적이 있으면 exit 1 (기본 blocker)

등급: BLOCKER 하나면 F, 아니면 MAJOR 개수로 S(0) / A(1-2) / B(3-4) / C(5+). MINOR는 등급에 넣지 않는다.
항목 정의는 ../references/rubric.md.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SEVERITY = {"MINOR": 0, "MAJOR": 1, "BLOCKER": 2}
RESERVED = ("anthropic", "claude")
XML_TAG = re.compile(r"</?[^\W\d][^<>]*>")
# _template/SKILL.md 를 복사하고 안 바꾼 흔적
PLACEHOLDERS = (
    "skill-name",
    "무엇을 하는 스킬인지",
    "이 스킬이 필요한 상황",
    "첫 단계 — 완료 조건",
    "결과가 맞았는지 확인하는 구체적인 방법",
)
TOC_HEADING = re.compile(r"^#+\s*(목차|contents|table of contents)\b", re.I)
MD_LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
REF_MAX_LINES = 100
RESOURCE_DIRS = ("scripts", "references")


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
        fm[key] = "" if val in ("|", ">", "|-", ">-") else val.strip("\"'")
    return None


def audit(skill_dir):
    findings = []

    def add(fid, sev, msg, file="SKILL.md"):
        findings.append({"id": fid, "severity": sev, "message": msg, "file": file})

    md = skill_dir / "SKILL.md"
    text = md.read_text(encoding="utf-8")
    fm = frontmatter(text)
    if fm is None:
        add("R0", "BLOCKER", "frontmatter 없음 또는 닫히지 않음")
        return fm, findings
    name, desc = fm.get("name", ""), fm.get("description", "")

    hits = [p for p in PLACEHOLDERS if p in text]
    if hits:
        add("R1", "BLOCKER", f"템플릿 placeholder 잔존: {hits}")
    if any(w in name for w in RESERVED):
        add("R4", "BLOCKER", f"name에 예약어 {RESERVED}")
    if XML_TAG.search(name) or XML_TAG.search(desc):
        add("R5", "BLOCKER", "name/description에 XML 태그")

    refs = sorted((skill_dir / "references").rglob("*.md")) if (skill_dir / "references").is_dir() else []
    for ref in refs:
        rel = ref.relative_to(skill_dir).as_posix()
        lines = ref.read_text(encoding="utf-8").splitlines()
        for target in MD_LINK.findall("\n".join(lines)):
            if "://" in target or not target.endswith(".md"):
                continue
            dest = (ref.parent / target).resolve()
            if dest != md.resolve() and skill_dir.resolve() in dest.parents:
                add("R2", "MAJOR", f"reference가 다른 문서({target})로 이어진다. SKILL.md에서 바로 링크한다", rel)
        if len(lines) > REF_MAX_LINES:
            head = lines[:40]
            if not any(TOC_HEADING.match(l) for l in head) and sum("](#" in l for l in head) < 3:
                add("R3", "MAJOR", f"{len(lines)}줄인데 맨 위에 목차 없음", rel)

    for d in RESOURCE_DIRS:
        base = skill_dir / d
        if not base.is_dir():
            continue
        for f in sorted(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            rel = f.relative_to(skill_dir).as_posix()
            if f.suffix == ".py":
                try:
                    compile(f.read_text(encoding="utf-8"), rel, "exec")
                except SyntaxError as e:
                    add("R6", "BLOCKER", f"파이썬 문법 오류: {e.msg} (줄 {e.lineno})", rel)
            elif f.suffix == ".sh":
                r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
                if r.returncode:
                    add("R6", "BLOCKER", f"셸 문법 오류: {r.stderr.strip()[:120]}", rel)
            if rel not in text and f.name not in text:
                add("R7", "MAJOR", "SKILL.md가 언급하지 않는 번들 파일 (안 읽히면 뺀다)", rel)
    return fm, findings


def grade(findings):
    if any(f["severity"] == "BLOCKER" for f in findings):
        return "F"
    major = sum(f["severity"] == "MAJOR" for f in findings)
    return "S" if major == 0 else "A" if major <= 2 else "B" if major <= 4 else "C"


def collect(paths):
    dirs = []
    for p in map(Path, paths):
        if (p / "SKILL.md").exists():
            dirs.append(p)
        else:
            # 여러 스킬이 든 폴더. _로 시작하는 폴더(_template 등)는 뺀다.
            dirs += sorted(d for d in p.iterdir() if (d / "SKILL.md").exists() and not d.name.startswith("_"))
    return dirs


def main(argv=None):
    ap = argparse.ArgumentParser(description="스킬 결정적 검사와 등급")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--semantic")
    ap.add_argument("--fail-on", choices=("blocker", "major"), default="blocker")
    args = ap.parse_args(argv)

    semantic = json.loads(Path(args.semantic).read_text(encoding="utf-8")) if args.semantic else []
    for s in semantic:
        if s.get("severity") not in SEVERITY:
            ap.error(f"--semantic: 알 수 없는 severity {s.get('severity')!r}")

    results = []
    for d in collect(args.paths):
        fm, findings = audit(d)
        name = (fm or {}).get("name") or d.name
        findings += [{**s, "file": "SKILL.md"} for s in semantic if s.get("skill") == name]
        results.append({"skill": name, "path": str(d), "grade": grade(findings), "findings": findings})

    if args.json:
        print(json.dumps({"skills": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"{r['skill']}: {r['grade']}")
            for f in r["findings"]:
                print(f"  [{f['severity']}] {f['id']} {f['file']}: {f['message']}")
        if not results:
            print("스킬 없음")

    threshold = SEVERITY[args.fail_on.upper()]
    failed = any(SEVERITY[f["severity"]] >= threshold for r in results for f in r["findings"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
