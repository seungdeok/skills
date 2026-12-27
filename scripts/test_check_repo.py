#!/usr/bin/env python3
"""check_repo.py 회귀 테스트. 임시 레포를 만들어 오류가 잡히는지 본다. 표준 라이브러리만."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(skills):
    """skills: {폴더명: SKILL.md 내용}. 목록 세 곳에 모두 등록한 레포에서 check_repo 출력을 돌려준다."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        shutil.copytree(ROOT / "scripts", t / "scripts")
        rows = "".join(f"| [{n}](skills/{n}) | x |\n" for n in skills)
        for readme in ("README.md", "README.en.md"):
            # 실제 README의 스킬 행은 빼고 테스트용 행만 넣는다
            base = "".join(l for l in (ROOT / readme).read_text(encoding="utf-8").splitlines(True) if "](skills/" not in l)
            (t / readme).write_text(base + rows, encoding="utf-8")
        (t / ".claude-plugin").mkdir()
        (t / ".claude-plugin" / "marketplace.json").write_text(json.dumps(
            {"plugins": [{"skills": [f"./skills/{n}" for n in skills]}]}))
        (t / "skills.sh.json").write_text(json.dumps({"groupings": [{"skills": list(skills)}]}))
        for n, body in skills.items():
            (t / "skills" / n).mkdir(parents=True)
            (t / "skills" / n / "SKILL.md").write_text(body, encoding="utf-8")
        r = subprocess.run([sys.executable, str(t / "scripts" / "check_repo.py")], capture_output=True, text=True)
        return r.returncode, r.stdout


def skill(name, desc, extra=""):
    return f"---\nname: {name}\ndescription: {desc}\n{extra}---\n본문\n"


CASES = [
    # (설명, skills, 출력에 있어야 할 문자열 또는 None=통과)
    ("정상", {"ok": skill("ok", "1 < 2 이고 3 > 1 이다")}, None),
    ("예약어 claude", {"my-claude": skill("my-claude", "x")}, "예약어"),
    ("예약어 anthropic", {"anthropic-x": skill("anthropic-x", "x")}, "예약어"),
    ("ASCII 태그", {"a": skill("a", "use <foo> here")}, "description에 XML 태그"),
    ("한글 태그", {"a": skill("a", "a <지시>x</지시> b")}, "description에 XML 태그"),
    ("name 불일치", {"a": skill("b", "x")}, "!= 폴더명"),
    ("100줄 초과", {"a": skill("a", "x") + "l\n" * 100}, "줄 (>= 100)"),
    ("지원 종료는 줄수 예외", {"a": skill("a", "x", "disable-model-invocation: true\n") + "l\n" * 100}, None),
]


def main():
    failed = 0
    for label, skills, expect in CASES:
        code, out = run(skills)
        ok = (code == 0) if expect is None else (code == 1 and expect in out)
        print(f"{'ok  ' if ok else 'FAIL'} {label}")
        if not ok:
            failed += 1
            print(out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
