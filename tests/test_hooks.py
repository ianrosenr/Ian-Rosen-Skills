"""Free unit tests for hooks/. Run: uv run --with pytest pytest tests/test_hooks.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"


def hook(name, role=None, **data):
    env = {k: v for k, v in os.environ.items() if k != "IRS_ROLE"} | ({"IRS_ROLE": role} if role else {})
    return subprocess.run([sys.executable, str(HOOKS / f"{name}.py")], input=json.dumps(data), capture_output=True, text=True, env=env)


@pytest.mark.parametrize("role", [None, "architecture"])
def test_skill_is_blocked_outside_its_own_session(role):
    r = hook("role_session", role, prompt="/irs:grill chunk 3", cwd="/tmp/my app")
    assert r.returncode == 2
    assert "cd '/tmp/my app' && python3 " in r.stderr
    assert r.stderr.strip().endswith("roles.py grill 'chunk 3'")


@pytest.mark.parametrize("prompt, role", [
    ("/irs:grill chunk 3", "grill"),
    ("/irs:implementme T-1 wave", "wave-implementme"),
    ("/irs:quick a tool", None),
    ("what does /irs:grill do?", None),
    ("/irs:grilled", None),
])
def test_prompt_is_allowed(prompt, role):
    assert hook("role_session", role, prompt=prompt, cwd="/tmp").returncode == 0


@pytest.mark.parametrize("command, code", [
    ("git push", 2),
    ("cd x && git -C y push -u origin HEAD", 2),
    ("git commit -m a; git push", 2),
    ("GH_TOKEN=x gh pr create --title a", 2),
    ("git stash push", 0),
    ("git log --grep push", 0),
    ("grep -rn 'git push' docs", 0),
    ("python3 - <<'E'\nt = '''\ngit push\n'''\nE", 0),
    ("cat <<'E' > a.md\ngit push\nE\ngit push", 2),
])
def test_subagent_cannot_publish(command, code, tmp_path):
    r = hook("agent_guard", hook_event_name="PreToolUse", agent_type="irs:implementer", tool_input={"command": command}, cwd=str(tmp_path), session_id="s")
    assert r.returncode == code


@pytest.mark.parametrize("command, code", [
    ("git commit --no-verify -m a", 2),
    ("git commit -m a --no-verify", 2),
    ("git commit --no-verif -m a", 2),
    ("git commit -n -m a", 2),
    ("git commit -anm a", 2),
    ("git add a && git -C x commit -qnm 'text'", 2),
    ("git commit -q -m a \\\n  -n", 2),
    ("git commit -m \"$(cat <<'E'\ntext\nE\n)\" -n", 2),
    ("git merge --no-verify main", 2),
    ("git commit -m 'never use -n or --no-verify'", 0),
    ("git commit -mnew", 0),
    ("git commit -uno -m a", 0),
    ("git commit -m a; git log -n 3", 0),
    ("git commit -m a | tail -n 1", 0),
    ("git log -n 3", 0),
    ("grep -rn -- --no-verify docs", 0),
    ("cat <<'E' > a.md\ngit commit -n\nE", 0),
])
@pytest.mark.parametrize("who", [{"agent_type": "irs:implementer"}, {"role": "implementer"}, {"role": "reviewer"}])
def test_an_agent_cannot_skip_the_git_hooks(command, code, who, tmp_path):
    r = hook("agent_guard", hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s", **who)
    assert r.returncode == code


def test_a_headless_agent_cannot_publish(tmp_path):
    assert hook("agent_guard", "implementer", hook_event_name="PreToolUse", tool_input={"command": "git push"}, cwd=str(tmp_path), session_id="s").returncode == 2
    assert hook("agent_guard", "grill", hook_event_name="PreToolUse", tool_input={"command": "git commit -n -m a"}, cwd=str(tmp_path), session_id="s").returncode == 0


@pytest.mark.parametrize("role, agent, tool, args, code", [
    ("wave-shipit", "", "Agent", {"subagent_type": "irs:implementer"}, 2),
    ("wave-shipit", "", "Agent", {"subagent_type": "irs:reviewer", "run_in_background": True}, 2),
    ("wave-shipit", "", "Agent", {"subagent_type": "irs:reviewer", "run_in_background": "false"}, 2),
    ("shipit", "", "Agent", {"subagent_type": "irs:implementer"}, 0),
    ("shipit", "", "Agent", {"subagent_type": "irs:reviewer", "run_in_background": "false"}, 0),
    ("shipit", "", "Bash", {"command": "sleep 540"}, 2),
    ("shipit", "", "Agent", {}, 0),
    ("shipit", "", "Agent", {"subagent_type": "general-purpose", "run_in_background": True}, 0),
    ("wave-shipit", "", "Agent", {"subagent_type": "irs:implementer", "run_in_background": False}, 0),
    ("wave-shipit", "", "Bash", {"command": "sleep 540; echo waiting"}, 2),
    ("wave-shipit", "", "Bash", {"command": "python3 checks.py 1"}, 0),
    ("wave-shipit", "irs:implementer", "Bash", {"command": "sleep 2; curl localhost"}, 0),
    ("grill", "", "Agent", {"subagent_type": "irs:implementer"}, 0),
    (None, "", "Agent", {"subagent_type": "irs:implementer"}, 0),
    (None, "", "Bash", {"command": "sleep 5"}, 0),
])
def test_shipit_never_waits_with_sleep(role, agent, tool, args, code, tmp_path):
    r = hook("agent_guard", role, hook_event_name="PreToolUse", agent_type=agent, tool_name=tool, tool_input=args, cwd=str(tmp_path), session_id="s")
    assert r.returncode == code


@pytest.fixture
def repo(tmp_path):
    for args in (["init", "-q"], ["config", "user.name", "t"], ["config", "user.email", "t@t"], ["config", "core.hooksPath", "/dev/null"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    (tmp_path / "a.py").write_text("a = 1\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)
    return tmp_path


def review(repo, work):
    common = {"agent_type": "irs:reviewer", "agent_id": "a1", "session_id": "s1", "cwd": str(repo)}
    hook("agent_guard", hook_event_name="SubagentStart", **common)
    work()
    hook("agent_guard", hook_event_name="SubagentStop", **common)


def push(repo, session="s1"):
    return hook("agent_guard", hook_event_name="PreToolUse", tool_input={"command": "git push"}, cwd=str(repo), session_id=session)


def test_push_is_blocked_after_the_reviewer_changed_a_file(repo):
    review(repo, lambda: (repo / "a.py").write_text("a = 2\n"))
    assert push(repo).returncode == 2
    assert "a.py" in push(repo).stderr
    assert push(repo, "new-run").returncode == 0


def test_push_is_blocked_after_the_reviewer_committed(repo):
    review(repo, lambda: subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "x"], cwd=repo, check=True))
    assert "HEAD" in push(repo).stderr


def test_push_is_allowed_after_a_review_with_only_a_test_cache(repo):
    review(repo, lambda: (repo / "cache").mkdir())
    assert push(repo).returncode == 0


def test_work_that_was_there_before_the_review_does_not_count(repo):
    (repo / "a.py").write_text("a = 2\n")
    review(repo, lambda: None)
    assert push(repo).returncode == 0


def test_the_review_record_does_not_turn_on_approve_plans(repo):
    """`.git/irs-review` is the old name of the approve-plans flag: wave.py and the Start call of shipit read it."""
    review(repo, lambda: None)  # a review in the main folder: build mode by hand, or comment mode
    assert not (repo / ".git" / "irs-review").exists()
