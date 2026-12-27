#!/usr/bin/env python3
"""skill-audit scripts/check.py 회귀 테스트. 표준 라이브러리만."""
import json
import os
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
        p.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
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
        if "Traceback" in r.stderr:
            raise SystemExit(f"check.py crashed:\n{r.stderr}")
        if r.returncode == 2:
            return 2, None, set()
        res = json.loads(r.stdout)["skills"][0]
        return r.returncode, res["grade"], {f["id"] for f in res["findings"]}


LONG_REF = "\n".join(f"줄 {i}" for i in range(120))
TOC_REF = "# 문서\n\n## 목차\n- a\n\n" + LONG_REF

CASES = [
    # (설명, files, 추가 인자, semantic, 기대 exit, 기대 등급, 있어야 할 ID)
    ("깨끗한 스킬", {"SKILL.md": GOOD_FM + "본문\n"}, [], None, 0, "S", set()),
    ("frontmatter 없음 → 입력 오류", {"SKILL.md": "본문\n"}, [], None, 2, None, set()),
    ("BOM 허용", {"SKILL.md": "\ufeff" + GOOD_FM}, [], None, 0, "S", set()),
    ("placeholder 줄 잔존", {"SKILL.md": GOOD_FM + "- 이 스킬이 필요한 상황\n"}, [], None, 1, "F", {"R1"}),
    ("placeholder name", {"SKILL.md": GOOD_FM.replace("name: demo", "name: skill-name")}, [], None, 1, "F", {"R1"}),
    ("본문 속 같은 단어는 placeholder 아님", {"SKILL.md": GOOD_FM + "`<skill-name>-workspace/` 에 둔다. 이 스킬이 필요한 상황은 드물다.\n"},
     [], None, 0, "S", set()),
    ("템플릿 평가 사례 잔존", {"SKILL.md": GOOD_FM, "evals/cases.json": '[{"query": "사용자가 실제로 칠 법한 문장"}]'},
     [], None, 1, "F", {"R1"}),
    ("채운 평가 사례는 정상", {"SKILL.md": GOOD_FM, "evals/cases.json": '[{"query": "데모 만들어줘"}]'}, [], None, 0, "S", set()),
    ("일부만 채운 평가 사례", {"SKILL.md": GOOD_FM, "evals/cases.json": json.dumps([
        {"skills": ["demo"], "query": "데모 만들어줘", "expected_behavior": ["데모를 만든다"]},
        {"skills": ["skill-name"], "query": "다른 표현으로 같은 일을 시키는 문장", "expected_behavior": ["관찰 가능한 기대 동작 1"]},
    ], ensure_ascii=False)}, [], None, 1, "F", {"R1"}),
    ("기대 동작에 템플릿 문구를 인용만 하면 정상", {"SKILL.md": GOOD_FM, "evals/cases.json": json.dumps([
        {"skills": ["demo"], "query": "평가 사례 틀 만들어줘",
         "expected_behavior": ["query 에 '사용자가 실제로 칠 법한 문장' 같은 자리표시를 넣는다"]},
    ], ensure_ascii=False)}, [], None, 0, "S", set()),
    ("query 가 문자열이 아니어도 죽지 않음", {"SKILL.md": GOOD_FM, "evals/cases.json": '[{"query": [1]}, {"query": {"a": 1}}, 3]'},
     [], None, 0, "S", set()),
    ("JSON 아닌 평가 파일은 R1 아님", {"SKILL.md": GOOD_FM, "evals/cases.json": "not json"}, [], None, 0, "S", set()),
    ("예약어", {"SKILL.md": GOOD_FM.replace("demo", "claude-demo", 1)}, [], None, 1, "F", {"R4"}),
    ("예약어 대소문자", {"SKILL.md": GOOD_FM.replace("demo", "Claude-demo", 1)}, [], None, 1, "F", {"R4"}),
    ("따옴표 값 뒤 YAML 주석은 무시", {"SKILL.md": GOOD_FM.replace("name: demo", 'name: "demo" # not claude <b>')},
     [], None, 0, "S", set()),
    ("따옴표 값 안의 예약어는 잡는다", {"SKILL.md": GOOD_FM.replace("name: demo", "name: 'claude-demo' # c")},
     [], None, 1, "F", {"R4"}),
    ("이스케이프된 큰따옴표 뒤 예약어는 값의 일부", {"SKILL.md": GOOD_FM.replace("name: demo", 'name: "x\\" # claude"')},
     [], None, 1, "F", {"R4"}),
    ("작은따옴표 '' 뒤 태그는 값의 일부", {"SKILL.md": GOOD_FM.replace("description: 데모를 만든다. 데모 요청에 쓴다.", "description: 'a '' # <b>'")},
     [], None, 1, "F", {"R5"}),
    ("따옴표 안의 # 은 주석 아님", {"SKILL.md": GOOD_FM.replace("name: demo", 'name: "a#claude"')}, [], None, 1, "F", {"R4"}),
    ("비UTF8 SKILL.md 는 R9 경고", {"SKILL.md": GOOD_FM.encode("utf-8") + b"\xff\xfe\n"}, [], None, 0, "S", {"R9"}),
    ("XML 태그", {"SKILL.md": GOOD_FM.replace("만든다.", "<b>만든다</b>.")}, [], None, 1, "F", {"R5"}),
    ("py 문법 오류", {"SKILL.md": GOOD_FM + "scripts/x.py\n", "scripts/x.py": "def (:\n"}, [], None, 1, "F", {"R6"}),
    ("py 비UTF8 + coding cookie 는 정상", {"SKILL.md": GOOD_FM + "scripts/x.py\n",
                                        "scripts/x.py": "# -*- coding: latin-1 -*-\ns = 'caf\xe9'\n".encode("latin-1")}, [], None, 0, "S", set()),
    ("sh 문법 오류", {"SKILL.md": GOOD_FM + "scripts/x.sh\n", "scripts/x.sh": "if then\n"}, [], None, 1, "F", {"R6"}),
    ("zsh 스크립트는 bash -n 안 함", {"SKILL.md": GOOD_FM + "scripts/x.sh\n", "scripts/x.sh": "#!/bin/zsh\nprint ${(U)x}\n"},
     [], None, 0, "S", set()),
    ("reference 체인", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": "[b](b.md)\n",
                       "references/b.md": "b\n"}, [], None, 0, "A", {"R2"}),
    ("reference 체인 <> · title 형식", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": '[b](<b.md> "t")\n',
                                     "references/b.md": "b\n"}, [], None, 0, "A", {"R2"}),
    ("reference-style 링크", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": "[b]\n\n[b]: b.md\n",
                            "references/b.md": "b\n"}, [], None, 0, "A", {"R2"}),
    ("자기 앵커 · 코드 블록 · 없는 파일 링크는 무시", {"SKILL.md": GOOD_FM + "references/a.md\n",
                                          "references/a.md": "[top](a.md#top)\n[x](CONTRIBUTING.md)\n```\n[b](b.md)\n```\n",
                                          "references/b.md": "b\n"}, [], None, 0, "S", set()),
    ("링크가 아닌 곳은 무시: 목록 속 펜스 · 4-backtick · 인라인 코드 · HTML 주석 · 각주",
     {"SKILL.md": GOOD_FM + "references/a.md\n", "references/b.md": "b\n", "references/a.md": (
         "- 예:\n  ```\n  [b](b.md)\n  ```\n"
         "````md\n```\n[b](b.md)\n```\n````\n"
         "`[b](b.md)` 처럼 쓴다\n"
         "<!-- [b](b.md) -->\n"
         "본문[^1]\n\n[^1]: b.md 참고\n")}, [], None, 0, "S", set()),
    ("링크 무시 구간 밖의 진짜 링크는 잡는다", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/b.md": "b\n",
                                        "references/a.md": "`code`\n<!-- c -->\n[b](b.md)\n"}, [], None, 0, "A", {"R2"}),
    ("인라인 코드 속 주석 기호는 주석이 아님", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/b.md": "b\n",
        "references/a.md": "쓰기: `<!--` 로 시작\n\n[b](b.md)\n\n`-->` 로 끝\n"}, [], None, 0, "A", {"R2"}),
    ("길이가 다른 backtick 은 짝이 아님", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/b.md": "b\n",
        "references/a.md": "a ` b [b](b.md) c `` d\n"}, [], None, 0, "A", {"R2"}),
    ("이스케이프된 backtick 은 코드가 아님", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/b.md": "b\n",
        "references/a.md": "\\` [b](b.md) \\`\n"}, [], None, 0, "A", {"R2"}),
    ("SKILL.md 역링크는 허용", {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": "[뒤로](../SKILL.md)\n"},
     [], None, 0, "S", set()),
    ("긴 reference 목차 없음", {"SKILL.md": GOOD_FM + "references/long.md\n", "references/long.md": LONG_REF},
     [], None, 0, "A", {"R3"}),
    ("긴 reference 목차 있음", {"SKILL.md": GOOD_FM + "references/long.md\n", "references/long.md": TOC_REF},
     [], None, 0, "S", set()),
    ("긴 reference 차례 · **목차**", {"SKILL.md": GOOD_FM + "references/long.md\n",
                                   "references/long.md": "**목차**\n" + LONG_REF}, [], None, 0, "S", set()),
    ("본문 제목 'Contents of ...' 은 목차 아님", {"SKILL.md": GOOD_FM + "references/long.md\n",
                                          "references/long.md": "## Contents of the response\n" + LONG_REF}, [], None, 0, "A", {"R3"}),
    ("안 쓰는 번들 파일은 MINOR", {"SKILL.md": GOOD_FM, "scripts/unused.py": "x = 1\n"}, [], None, 0, "S", {"R7"}),
    ("MINOR 는 --fail-on major 에 안 걸림", {"SKILL.md": GOOD_FM, "scripts/unused.py": "x = 1\n"}, ["--fail-on", "major"], None, 0, "S", {"R7"}),
    ("다른 스크립트가 import 하면 사용 중", {"SKILL.md": GOOD_FM + "scripts/main.py\n", "scripts/main.py": "import helper\n",
                                       "scripts/helper.py": "x = 1\n", "scripts/__init__.py": ""}, [], None, 0, "S", set()),
    ("숨김 · 벤더 폴더 무시", {"SKILL.md": GOOD_FM, "scripts/.DS_Store": "x", "scripts/.venv/bad.py": "def (:\n",
                            "scripts/node_modules/a.js": "x"}, [], None, 0, "S", set()),
    ("이름 일부만 같으면 언급 아님", {"SKILL.md": GOOD_FM + "scripts/check_all.py\n", "scripts/check_all.py": "x = 1\n",
                                "scripts/all.py": "x = 1\n"}, [], None, 0, "S", {"R7"}),
    ("폴더 자체를 언급하면 그 안 파일은 사용 중", {"SKILL.md": GOOD_FM + "`scripts/lib/` 의 모듈을 쓴다\n",
                                         "scripts/lib/a.py": "x = 1\n"}, [], None, 0, "S", set()),
    ("--fail-on major", {"SKILL.md": GOOD_FM + "references/long.md\n", "references/long.md": LONG_REF},
     ["--fail-on", "major"], None, 1, "A", {"R3"}),
    ("의미 지적 합산 → B", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": f"T{i}", "severity": "MAJOR", "message": "m"} for i in range(1, 4)], 0, "B", {"T1", "T2", "T3"}),
    ("MAJOR 5개 → C", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": f"T{i}", "severity": "MAJOR", "message": "m"} for i in range(1, 6)], 0, "C", {"T5"}),
    ("MINOR는 등급 제외", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "demo", "id": "T6", "severity": "MINOR", "message": "m"}], 0, "S", {"T6"}),
    ("없는 스킬 이름의 의미 지적 → 입력 오류", {"SKILL.md": GOOD_FM}, [],
     [{"skill": "other", "id": "T1", "severity": "MAJOR", "message": "m"}], 2, None, set()),
    ("의미 지적 필드 누락 → 입력 오류", {"SKILL.md": GOOD_FM}, [], [{"skill": "demo", "severity": "MAJOR"}], 2, None, set()),
    ("의미 지적이 목록 아님 → 입력 오류", {"SKILL.md": GOOD_FM}, [], {"skill": "demo"}, 2, None, set()),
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


def run_raw(*args):
    return subprocess.run([sys.executable, str(CHECK), *args], capture_output=True, text=True)


def test_input_errors():
    """경로·읽기 오류는 traceback 없이 exit 2."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "empty").mkdir()
        (t / "f.txt").write_text("x")
        (t / "dirskill" / "SKILL.md").mkdir(parents=True)
        bad = make(tmp, {"SKILL.md": GOOD_FM})
        (bad / "sem.json").write_text("{not json")
        cases = [
            run_raw(str(t / "missing")),
            run_raw(str(t / "f.txt")),
            run_raw(str(t / "empty")),
            run_raw(str(t / "dirskill")),
            run_raw(str(bad), "--semantic", str(bad / "sem.json")),
            run_raw(str(bad), "--semantic", str(t / "nope.json")),
        ]
        return all(r.returncode == 2 and "Traceback" not in r.stderr for r in cases)


def test_skill_md_path_and_nonutf8():
    """SKILL.md 경로를 직접 줘도 되고, 비UTF8 reference 는 죽지 않는다."""
    with tempfile.TemporaryDirectory() as tmp:
        root = make(tmp, {"SKILL.md": GOOD_FM + "references/a.md\n", "references/a.md": b"\xff\xfe broken\n"})
        r = run_raw(str(root / "SKILL.md"), "--json")
        return r.returncode == 0 and "Traceback" not in r.stderr and json.loads(r.stdout)["skills"][0]["grade"] == "S"


def test_repo_template_is_placeholder():
    """이 레포의 _template 을 그대로 복사하면 R1 BLOCKER 가 나야 한다 (placeholder 목록과 템플릿 동기화)."""
    tpl = CHECK.parents[3] / "skills" / "_template" / "SKILL.md"
    if not tpl.exists():
        return True  # 레포 밖에 설치된 경우
    with tempfile.TemporaryDirectory() as tmp:
        root = make(tmp, {"SKILL.md": tpl.read_text(encoding="utf-8")})
        code, grade, ids = run({"SKILL.md": tpl.read_text(encoding="utf-8")})
        evals = tpl.parent / "evals" / "cases.json"
        if evals.exists():
            # SKILL.md 를 채워도 평가 사례가 템플릿 그대로면 R1
            c2, g2, i2 = run({"SKILL.md": GOOD_FM, "evals/cases.json": evals.read_text(encoding="utf-8")})
            if not (c2 == 1 and "R1" in i2):
                return False
        return code == 1 and grade == "F" and "R1" in ids


def test_one_bad_skill_does_not_abort():
    """여러 스킬 중 하나가 frontmatter 없으면 그 스킬만 error, 나머지는 등급, exit 2."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "bad").mkdir()
        (t / "bad" / "SKILL.md").write_text("본문\n", encoding="utf-8")
        (t / "demo").mkdir()
        (t / "demo" / "SKILL.md").write_text(GOOD_FM, encoding="utf-8")
        r = run_raw(str(t), "--json")
        skills = {s["skill"]: s for s in json.loads(r.stdout)["skills"]}
        return r.returncode == 2 and "error" in skills["bad"] and skills["demo"]["grade"] == "S"


def no_crash(r, code=2):
    return r.returncode == code and "Traceback" not in r.stderr


def test_unreadable_files():
    """읽을 수 없는 reference·스크립트·폴더는 R6 BLOCKER 나 조용한 통과가 아니라 입력 오류(exit 2)."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return True  # root 는 권한을 무시한다
    results = []
    for rel, mode in (("references/a.md", 0), ("scripts/x.py", 0), ("scripts/x.sh", 0), ("scripts", 0),
                      ("scripts", 0o444), ("references", 0o444), (None, 0)):  # 444: 목록은 보이고 stat 은 안 됨
        with tempfile.TemporaryDirectory() as tmp:
            root = make(tmp, {"SKILL.md": GOOD_FM + "references/a.md scripts/x.py scripts/x.sh\n",
                              "references/a.md": "a\n", "scripts/x.py": "x = 1\n", "scripts/x.sh": "echo\n"})
            target = root / rel if rel else Path(tmp)
            target.chmod(mode)
            try:
                r = run_raw(str(root if rel else Path(tmp)), "--json")
            finally:
                target.chmod(0o755)
            ok = no_crash(r)
            if ok and rel:
                ok = "error" in json.loads(r.stdout)["skills"][0]
            results.append(ok)
    return all(results)


def test_deep_expression():
    """너무 깊은 파이썬 식: compile() 의 RecursionError 한계는 플랫폼 C 스택마다 달라서,
    traceback 없이 S(컴파일됨) 또는 R6(RecursionError) 중 하나면 통과. 3.9 는 더 깊으면 segfault 라 깊이를 키우지 않는다."""
    code, grade, ids = run({"SKILL.md": GOOD_FM + "scripts/x.py\n", "scripts/x.py": "x=" + "1+" * 50000 + "1\n"})
    return (code, grade, ids) in ((0, "S", set()), (1, "F", {"R6"}))


def test_unreadable_skill_among_many():
    """여러 스킬 중 한 폴더를 읽을 수 없어도 나머지는 등급, 그 스킬은 error, exit 2."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return True
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for n in ("bad", "ok"):
            (t / n).mkdir()
            (t / n / "SKILL.md").write_text(GOOD_FM.replace("demo", n, 1), encoding="utf-8")
        (t / "bad").chmod(0)
        try:
            outs = [run_raw(str(t), "--json"), run_raw(str(t / "ok"), str(t / "bad"), "--json")]
        finally:
            (t / "bad").chmod(0o755)
        for r in outs:
            if not no_crash(r):
                return False
            skills = {s["skill"]: s for s in json.loads(r.stdout)["skills"]}
            if not ("error" in skills["bad"] and skills["ok"]["grade"] == "S"):
                return False
        return True


def test_deep_json():
    """깊게 중첩된 --semantic · cases.json 도 traceback 없이 처리."""
    deep = "[" * 100000 + "]" * 100000
    with tempfile.TemporaryDirectory() as tmp:
        root = make(tmp, {"SKILL.md": GOOD_FM, "evals/cases.json": deep})
        (Path(tmp) / "sem.json").write_text(deep)
        a = run_raw(str(root), "--semantic", str(Path(tmp) / "sem.json"))
        b = run_raw(str(root), "--json")
        return no_crash(a) and no_crash(b, 0)


def test_r7_linear():
    """번들 파일 800개도 몇 초 안에 끝난다 (파일을 한 번씩만 읽는다)."""
    import time
    files = {"SKILL.md": GOOD_FM + "".join(f"scripts/m{i}.py\n" for i in range(800))}
    files.update({f"scripts/m{i}.py": f"x = {i}\n" for i in range(800)})
    with tempfile.TemporaryDirectory() as tmp:
        root = make(tmp, files)
        start = time.monotonic()
        r = run_raw(str(root), "--json")
        return no_crash(r, 0) and time.monotonic() - start < 5


def test_self_mention_only():
    """자기 자신 안에서만 이름이 나오는 파일은 여전히 R7."""
    code, grade, ids = run({"SKILL.md": GOOD_FM, "scripts/solo.py": "# usage: solo.py\n"})
    return code == 0 and ids == {"R7"}


def main():
    failed = 0
    for label, files, args, sem, exp_code, exp_grade, exp_ids in CASES:
        code, grade, ids = run(files, *args, semantic=sem)
        ok = code == exp_code and grade == exp_grade and exp_ids <= ids and (exp_ids or not ids)
        print(f"{'ok  ' if ok else 'FAIL'} {label} (exit {code}, {grade}, {sorted(ids)})")
        failed += not ok
    for label, fn in (("_template 제외", test_template_skipped), ("입력 오류는 exit 2", test_input_errors),
                      ("SKILL.md 경로 · 비UTF8", test_skill_md_path_and_nonutf8),
                      ("_template 은 placeholder", test_repo_template_is_placeholder),
                      ("스킬 하나가 망가져도 계속", test_one_bad_skill_does_not_abort),
                      ("읽을 수 없는 파일·폴더는 exit 2", test_unreadable_files),
                      ("깊은 JSON 은 traceback 없음", test_deep_json),
                      ("깊은 파이썬 식은 traceback 없음", test_deep_expression),
                      ("읽을 수 없는 스킬 폴더 하나가 있어도 계속", test_unreadable_skill_among_many),
                      ("R7 은 파일 수에 선형", test_r7_linear),
                      ("자기 언급만 있으면 R7", test_self_mention_only)):
        ok = fn()
        print(f"{'ok  ' if ok else 'FAIL'} {label}")
        failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
