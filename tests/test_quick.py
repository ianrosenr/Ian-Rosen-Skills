"""Free test for skills/quick/quick.py, with a fake `claude` and `gh`. Run: uv run --with pytest pytest tests/test_quick.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

QUICK = Path(__file__).resolve().parents[1] / "skills" / "quick" / "quick.py"
SPEC = "# A tool\nslug: tool | automerge: no\n\n## Goal\nIt works.\n\n## Security and cost\n- none\n"
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path
prompt = sys.argv[2]
with open(os.environ["PROMPTS"], "a") as f:
    f.write(prompt + "\n")
out = Path(re.search(r"output (\S+?)\.?$", prompt).group(1))
if "build rules" in prompt:
    Path("tool.py").write_text("1\n")
    subprocess.run(["git", "add", "tool.py"], check=True)
    subprocess.run(["git", "commit", "-q", "-m", "tool"], check=True)
answer = json.loads(os.environ["ANSWERS"]).get(out.stem, {"status": "done", "verdict": "clean"})
if answer is not None:
    out.write_text(json.dumps(answer))
print(json.dumps({"result": "done", "total_cost_usd": 1}))
'''


def quick(tmp_path, **answers):
    """Run quick.py. answers: {name of the output file: its JSON, or None: the session writes no file}. Return (the result, the prompts, git)."""
    answers = {k.replace("_", "-"): v for k, v in answers.items()}
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "PROMPTS": str(tmp_path / "prompts"), "ANSWERS": json.dumps(answers),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def git(*args, cwd=tmp_path / "app"):
        return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q", "--bare", "-b", "main", "app.git", cwd=tmp_path)
    git("clone", "-q", "app.git", "app", cwd=tmp_path)
    git("checkout", "-q", "-B", "main")
    git("commit", "-q", "--allow-empty", "-m", "start")
    git("push", "-q", "-u", "origin", "main")
    (tmp_path / "app" / "tool.md").write_text(SPEC)
    (tmp_path / "bin").mkdir()
    for name, text in (("claude", FAKE_CLAUDE), ("gh", "#!/bin/sh\n[ \"$2\" = create ] && echo https://x/pull/1\nexit 0\n")):
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    r = subprocess.run([sys.executable, str(QUICK), "tool.md"], cwd=tmp_path / "app", env=env, capture_output=True, text=True)
    assert r.stdout, r.stderr
    return json.loads(r.stdout), (tmp_path / "prompts").read_text().splitlines(), git


def test_the_check_session_gets_the_base_commit(tmp_path):
    result, prompts, git = quick(tmp_path)
    assert result["state"] == "PR waits for you" and result["verdict"] == "clean"
    check = next(p for p in prompts if "check rules" in p)
    assert f"base {git('rev-parse', 'main')}, round 1" in check  # before: `base reviewer.md`


def test_a_build_that_could_not_finish_stops(tmp_path):
    result, prompts, _ = quick(tmp_path, build_1={"status": "failing", "test_output": "2 failed"})
    assert result["state"] == "failed" and "2 failed" in result["detail"] and len(prompts) == 1


def test_a_check_with_no_result_runs_again_and_never_starts_a_fix(tmp_path):
    result, prompts, _ = quick(tmp_path, check_1=None)
    assert result["state"] == "PR waits for you"
    assert result["verdict"] == "none" and sum("check rules" in p for p in prompts) == 2 and not any("mode fix" in p for p in prompts)


def test_the_second_check_gets_the_result_of_the_fix(tmp_path):
    result, prompts, _ = quick(tmp_path, check_1={"verdict": "findings", "findings": [{"id": "F-1", "problem": "p"}]}, fix_1={"status": "done", "disputed": [{"finding": "F-1", "evidence": "e"}]})
    assert result["verdict"] == "clean" and "/fix-1.json, fix_base" in next(p for p in prompts if "round 2" in p)
