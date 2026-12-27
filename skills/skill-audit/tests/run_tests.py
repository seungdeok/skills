#!/usr/bin/env python3
"""skill-audit scripts/check.py 회귀 테스트. 표준 라이브러리만."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check.py"
GOOD_FM = "---\nname: demo\ndescription: 데모를 만든다. 데모 요청에 쓴다.\n---\n"


def make(tmp, files):
    root = Path(tmp) / "demo"
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def run(files, *args, semantic=None):
    with tempfile.TemporaryDirectory() as tmp:
        root = make(tmp, files)
        extra = list(args)
        if semantic is not None:
            sp = Path(tmp) / "sem.json"
            sp.write_text(json.dumps(semantic), encoding="utf-8")
            extra += ["--semantic", str(sp)]
        r = subprocess.run([sys.executable, str(CHECK), str(root), "--json", *extra], capture_output=True, text=True)
        if r.returncode not in (0, 1):
            raise SystemExit(f"check.py crashed:\n{r.stderr}")
        res = json.loads(r.stdout)["skills"][0]
        return r.returncode, res["grade"], {f["id"] for f in res["findings"]}


LONG_REF = "\n".join(f"줄 {i}" for i in range(120))
TOC_REF = "# 문서\n\n## 목차\n- a\n\n" + LONG_REF

CASES = [
    # (설명, files, 추가 인자, semantic, 기대 exit, 기대 등급, 있어야 할 ID)
    ("깨끗한 스킬", {"SKILL.md": GOOD_FM + "본문\n"}, [], None, 0, "S", set()),
    ("frontmatter 없음", {"SKILL.md": "본문\n"}, [], None, 1, "F", {"R0"}),
    ("placeholder 잔존", {"SKILL.md": GOOD_FM + "- 이 스킬이 필요한 상황\n"}, [], None, 1, "F", {"R1"}),
    ("예약어", {"SKILL.md": GOOD_FM.replace("demo", "claude-demo", 1)}, [], None, 1, "F", {"R4"}),
    ("XML 태그", {"SKILL.md": GOOD_FM.replace("만든다.", "<b>만든다</b>.")}, [], None, 1, "F", {"R5"}),
    ("py 문법 오류", {"SKILL.md": GOOD_FM + "scripts/x.py\n", "scripts/x.py": "def (:\n"}, [], None, 1, "F", {"R6"}),
    ("sh 문법 오류", {"SKILL.md": GOOD_FM + "scripts/x.sh\n", "scripts/x.sh": "if then\n"}, [], None, 1, "F", {"R6"}),
    ("reference 체인", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": "[b](b.md)\n",
                       "references/b.md": "b\n"}, [], None, 0, "A", {"R2", "R7"}),
    ("SKILL.md 역링크는 허용", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": "[뒤로](../SKILL.md)\n"},
     [], None, 0, "S", set()),
    ("긴 reference 목차 없음", {"SKILL.md": GOOD_FM + "references/long.md\n", "references/long.md": LONG_REF},
     [], None, 0, "A", {"R3"}),
    ("긴 reference 목차 있음", {"SKILL.md": GOOD_FM + "references/long.md\n", "references/long.md": TOC_REF},
     [], None, 0, "S", set()),
    ("안 쓰는 번들 파일", {"SKILL.md": GOOD_FM, "scripts/unused.py": "x = 1\n"}, [], None, 0, "A", {"R7"}),
    ("--fail-on major", {"SKILL.md": GOOD_FM, "scripts/unused.py": "x = 1\n"}, ["--fail-on", "major"], None, 1, "A", {"R7"}),
    ("의미 지적 합산 → B", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": f"T{i}", "severity": "MAJOR", "message": "m"} for i in range(1, 4)], 0, "B", {"T1", "T2", "T3"}),
    ("MAJOR 5개 → C", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": f"T{i}", "severity": "MAJOR", "message": "m"} for i in range(1, 6)], 0, "C", {"T5"}),
    ("MINOR는 등급 제외", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": "T6", "severity": "MINOR", "message": "m"}], 0, "S", {"T6"}),
    ("다른 스킬 지적은 무시", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "other", "id": "T1", "severity": "MAJOR", "message": "m"}], 0, "S", set()),
]


def test_template_skipped():
    """여러 스킬이 든 폴더를 주면 _template 같은 _ 폴더는 뺀다."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "_template").mkdir()
        (t / "_template" / "SKILL.md").write_text("---\nname: skill-name\ndescription: x\n---\n", encoding="utf-8")
        (t / "demo").mkdir()
        (t / "demo" / "SKILL.md").write_text(GOOD_FM, encoding="utf-8")
        r = subprocess.run([sys.executable, str(CHECK), str(t), "--json"], capture_output=True, text=True)
        names = [s["skill"] for s in json.loads(r.stdout)["skills"]]
        return r.returncode == 0 and names == ["demo"]


def main():
    failed = 0
    for label, files, args, sem, exp_code, exp_grade, exp_ids in CASES:
        code, grade, ids = run(files, *args, semantic=sem)
        ok = code == exp_code and grade == exp_grade and exp_ids <= ids and (exp_ids or not ids)
        print(f"{'ok  ' if ok else 'FAIL'} {label} (exit {code}, {grade}, {sorted(ids)})")
        failed += not ok
    ok = test_template_skipped()
    print(f"{'ok  ' if ok else 'FAIL'} _template 제외")
    failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
