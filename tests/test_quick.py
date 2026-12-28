"""Free test for skills/quick/quick.py, with a fake `claude` and `gh`. Run: uv run --with pytest pytest tests/test_quick.py"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

QUICK = Path(__file__).resolve().parents[1] / "skills" / "quick" / "quick.py"
SPEC = "# A tool\nslug: tool | automerge: no\n\n## Goal\nIt works.\n\n## Security and cost\n- none\n"
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path
prompt = sys.stdin.read()
resumed = "--resume" in sys.argv
with open(os.environ["PROMPTS"], "a") as f:
    f.write(json.dumps({"prompt": prompt, "args": sys.argv[1:], "role": os.environ.get("IRS_ROLE")}) + "\n")
if resumed:
    print(json.dumps({"result": "done", "session_id": "s", "total_cost_usd": 1}))
    sys.exit()
out = Path(re.search(r"(?m)^out: (\S+)$", prompt).group(1))
if out.stem == "build-1":
    more = json.loads(os.environ["MORE"])
    name = Path(more.get("file", "tool.py"))
    name.parent.mkdir(parents=True, exist_ok=True)
    name.write_text("1\n")
    if more.get("spec"):
        Path("tool.md").write_text(more["spec"])
    subprocess.run(["git", "add", "tool.md", str(name)], check=True)
    subprocess.run(["git", "commit", "-q", "-m", "tool"], check=True)
answer = json.loads(os.environ["ANSWERS"]).get(out.stem, {"verdict": "clean"} if "check" in out.stem else {"status": "done"})
if answer is not None:
    out.write_text(json.dumps(answer))
print(json.dumps({"result": "done", "session_id": "s", "total_cost_usd": 1}))
'''


def quick(tmp_path, spec=None, file="tool.py", plan=None, **answers):
    """Run quick.py. answers: {name of the output file: its JSON, or None: the session writes no file}. Return (the result, the prompts, git)."""
    answers = {k.replace("_", "-"): v for k, v in answers.items()}
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "PROMPTS": str(tmp_path / "prompts"), "ANSWERS": json.dumps(answers), "MORE": json.dumps({"spec": spec, "file": file}),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def git(*args, cwd=tmp_path / "app"):
        return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q", "--bare", "-b", "main", "app.git", cwd=tmp_path)
    git("clone", "-q", "app.git", "app", cwd=tmp_path)
    git("checkout", "-q", "-B", "main")
    if plan:
        (tmp_path / "app" / plan).write_text("plan\n")
        git("add", plan)
    git("commit", "-q", "--allow-empty", "-m", "start")
    git("push", "-q", "-u", "origin", "main")
    (tmp_path / "app" / "tool.md").write_text(SPEC)
    (tmp_path / "bin").mkdir()
    for name, text in (("claude", FAKE_CLAUDE), ("gh", "#!/bin/sh\n[ \"$2\" = create ] && echo https://x/pull/1\nexit 0\n")):
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    r = subprocess.run([sys.executable, str(QUICK), "tool.md"], cwd=tmp_path / "app", env=env, capture_output=True, text=True)
    assert r.stdout, r.stderr
    return json.loads(r.stdout), [json.loads(x) for x in (tmp_path / "prompts").read_text().splitlines()] if (tmp_path / "prompts").exists() else [], git


def label(call):
    return re.search(r"(?m)^out: \S+/([\w-]+)\.json$", call["prompt"] + "\nout: x/again.json")[1]


def rules(call):
    a = call["args"]
    return a[a.index("--append-system-prompt-file") + 1]


def test_each_session_gets_its_own_rules_and_the_spec_whole(tmp_path):
    result, calls, git = quick(tmp_path)
    assert result["state"] == "PR waits for you" and result["verdict"] == "clean"
    assert [label(c) for c in calls] == ["build-1", "check-1", "page"] and {c["role"] for c in calls} == {"quick-agent"}
    assert f"base: {git('rev-parse', 'main')}" in calls[1]["prompt"] and all("It works." in c["prompt"] for c in calls)
    assert len({rules(c) for c in calls}) == 3 and calls[1]["args"][calls[1]["args"].index("--tools") + 1] == "Read,Bash"


@pytest.mark.parametrize(("plan", "starts"), [("plan.md", False), ("PLAN.md", True)])
def test_only_a_file_with_the_exact_name_plan_md_stops_the_build(tmp_path, plan, starts):
    result, calls, _ = quick(tmp_path, plan=plan)
    assert bool(calls) == starts and ("full flow" in result.get("detail", "")) != starts


def test_a_build_that_could_not_finish_stops(tmp_path):
    result, calls, _ = quick(tmp_path, build_1={"status": "failing", "test_output": "2 failed"})
    assert result["state"] == "failed" and "2 failed" in result["detail"] and len(calls) == 1


def test_a_check_with_no_result_is_asked_again_and_never_starts_a_fix(tmp_path):
    result, calls, _ = quick(tmp_path, check_1=None)
    assert result["state"] == "PR waits for you" and result["verdict"] == "none"
    assert [label(c) for c in calls] == ["build-1", "check-1", "again", "page"] and "--resume" in calls[2]["args"]


def test_the_second_check_gets_the_result_of_the_fix(tmp_path):
    result, calls, _ = quick(tmp_path, check_1={"verdict": "findings", "findings": [{"id": "F-1", "problem": "p"}]}, fix_1={"status": "done", "disputed": [{"finding": "F-1", "evidence": "why not"}]})
    second = next(c["prompt"] for c in calls if label(c) == "check-2")
    assert result["verdict"] == "clean" and "why not" in second and "fix base: " in second and '"problem": "p"' in second


def test_a_build_that_changes_the_stop_list_stops_before_the_check(tmp_path):
    result, calls, _ = quick(tmp_path, spec=SPEC.replace("- none", "- paid: yes"))
    assert result["state"] == "failed" and "Security and cost" in result["detail"] and len(calls) == 1


@pytest.mark.parametrize("name", ["Dockerfile", ".github/dependabot.yml", "tokens.yaml"])
def test_a_pr_with_a_deploy_or_secret_file_never_merges_alone(tmp_path, name):
    result, _, _ = quick(tmp_path, file=name)
    assert result["state"] == "PR waits for you" and "files of this kind" in result["reason"]
