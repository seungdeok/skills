#!/usr/bin/env python3
"""레포 정합성 검사. 구조와 목록 불일치만 잡는다 — 리뷰 룰은 사람이 본다.

사용: python3 scripts/check_repo.py [--tests]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_LINES = 100
MAX_DESC = 1024
RESERVED = ("anthropic", "claude")
XML_TAG = re.compile(r"</?[^\W\d][^<>]*>")

# 패턴 소스가 자기 자신에 걸리지 않게 작성되어 있다.
SECRET_PATTERNS = [
    ("개인 경로", re.compile(r"/(?:Users|home)/[a-z][\w.-]*/")),
    ("이메일", re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z][\w.]*")),
    ("토큰", re.compile(r"\b(?:ghp_[A-Za-z0-9]{36}|github_pat_\w{20,}|sk-[A-Za-z0-9-]{20,}|AKIA[0-9A-Z]{16}|xox[abprs]-[\w-]{10,})")),
]
ALLOWED_EMAIL = re.compile(r"@(?:example\.(?:com|org)|users\.noreply\.github\.com)$|^noreply@")
SKIP_DIRS = {".git", ".omc", ".claude", "__pycache__", "node_modules"}
TEXT_EXT = {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".sh", ".toml", ".js", ".ts", ".html"}


def parse_frontmatter(text):
    """--- 블록의 key: value 를 읽는다. `|` / `>` 블록 스칼라도 처리."""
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
        if val in ("|", ">", "|-", ">-"):
            val = ""
        fm[key] = val.strip("\"'")
    return None  # 닫는 --- 없음


def skill_dirs():
    return sorted(p for p in SKILLS.iterdir() if p.is_dir() and not p.name.startswith("_")) if SKILLS.exists() else []


def check_skills(errors):
    for d in skill_dirs():
        md = d / "SKILL.md"
        if not md.exists():
            errors.append(f"{d.name}: SKILL.md 없음")
            continue
        text = md.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if fm is None:
            errors.append(f"{d.name}: frontmatter 없음 또는 닫히지 않음")
            continue
        if not NAME_RE.match(d.name):
            errors.append(f"{d.name}: 폴더명은 소문자-하이픈만")
        if fm.get("name") != d.name:
            errors.append(f"{d.name}: frontmatter name({fm.get('name')!r}) != 폴더명")
        name = fm.get("name", "")
        if any(w in name for w in RESERVED):
            errors.append(f"{d.name}: name에 예약어 {RESERVED} 금지")
        if XML_TAG.search(name):
            errors.append(f"{d.name}: name에 XML 태그 금지")
        desc = fm.get("description", "")
        if XML_TAG.search(desc):
            errors.append(f"{d.name}: description에 XML 태그 금지")
        if not desc:
            errors.append(f"{d.name}: description 필수")
        elif len(desc) > MAX_DESC:
            errors.append(f"{d.name}: description {len(desc)}자 > {MAX_DESC}")
        deprecated = fm.get("disable-model-invocation", "").lower() == "true"
        n = len(text.splitlines())
        if not deprecated and n >= MAX_LINES:
            errors.append(f"{d.name}: SKILL.md {n}줄 (>= {MAX_LINES})")


def check_lists(errors):
    dirs = {d.name for d in skill_dirs()}
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    mp = {Path(s).name for p in market.get("plugins", []) for s in p.get("skills", [])}
    bad_paths = [s for p in market.get("plugins", []) for s in p.get("skills", []) if not s.startswith("./skills/")]
    if bad_paths:
        errors.append(f"marketplace.json: ./skills/<name> 형식이 아님: {bad_paths}")
    sh = json.loads((ROOT / "skills.sh.json").read_text(encoding="utf-8"))
    grouped = [s for g in sh.get("groupings", []) for s in g.get("skills", [])]
    dup = {s for s in grouped if grouped.count(s) > 1}
    if dup:
        errors.append(f"skills.sh.json: 여러 그룹에 중복: {sorted(dup)}")
    readmes = [(p.name, set(re.findall(r"\]\(skills/([^/)]+)/?\)", p.read_text(encoding="utf-8"))))
               for p in (ROOT / "README.md", ROOT / "README.en.md") if p.exists()]
    for label, found in (*readmes, ("marketplace.json", mp), ("skills.sh.json", set(grouped))):
        if found - dirs:
            errors.append(f"{label}: 폴더 없는 스킬 {sorted(found - dirs)}")
        if dirs - found:
            errors.append(f"{label}: 누락된 스킬 {sorted(dirs - found)}")


def check_external(errors):
    """setup-external.sh 의 SILBAL_SKILLS 가 두 README 에 다 있는지."""
    sh = ROOT / "scripts" / "setup-external.sh"
    if not sh.exists():
        return
    m = re.search(r"SILBAL_SKILLS=\(([^)]*)\)", sh.read_text(encoding="utf-8"))
    names = m.group(1).split() if m else []
    if not names:
        errors.append("setup-external.sh: SILBAL_SKILLS 목록을 찾지 못함")
    for readme in ("README.md", "README.en.md"):
        text = (ROOT / readme).read_text(encoding="utf-8")
        missing = [n for n in names if f"`{n}`" not in text]
        if missing:
            errors.append(f"{readme}: setup-external.sh 의 스킬이 없음 {missing}")


def check_secrets(errors):
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in TEXT_EXT or SKIP_DIRS & set(path.relative_to(ROOT).parts):
            continue
        rel = path.relative_to(ROOT)
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                for m in pat.finditer(line):
                    if label == "이메일" and ALLOWED_EMAIL.search(m.group(0)):
                        continue
                    errors.append(f"{rel}:{i}: {label} 의심 ({m.group(0)[:40]})")


def run_tests(errors):
    for d in skill_dirs():
        t = d / "tests" / "run_tests.py"
        if not t.exists():
            continue
        r = subprocess.run([sys.executable, str(t)], cwd=d, capture_output=True, text=True)
        status = "ok" if r.returncode == 0 else "FAIL"
        print(f"[test] {d.name}: {status}")
        if r.returncode:
            errors.append(f"{d.name}: 테스트 실패\n{r.stdout}{r.stderr}")


def main():
    errors = []
    check_skills(errors)
    check_lists(errors)
    check_external(errors)
    check_secrets(errors)
    if "--tests" in sys.argv:
        run_tests(errors)
    for e in errors:
        print(f"✗ {e}")
    print(f"{len(skill_dirs())}개 스킬, 오류 {len(errors)}개")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
