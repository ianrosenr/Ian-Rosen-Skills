"""Free unit tests for hooks/. Run: uv run --with pytest pytest tests/test_hooks.py"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"


def hook(name, role=None, env_more=None, **data):
    env = {k: v for k, v in os.environ.items() if k not in ("IRS_ROLE", "IRS_HOME_CHAT")} | ({"IRS_ROLE": role} if role else {})
    env |= {"PATH": "/usr/bin:/bin", **(env_more or {})}  # without the short commands of this Mac
    return subprocess.run([sys.executable, str(HOOKS / f"{name}.py")], input=json.dumps(data), capture_output=True, text=True, env=env)


@pytest.mark.parametrize("role", [None, "architecture"])
def test_skill_is_blocked_outside_its_own_session(role):
    r = hook("role_session", role, prompt="/irs:grill chunk 3", cwd="/tmp/my app")
    assert r.returncode == 2
    assert "cd '/tmp/my app' && python3 " in r.stderr
    assert r.stderr.strip().endswith("roles.py grill 'chunk 3'")


@pytest.mark.parametrize("role", [None, "shipit", "planner"])
def test_shipit_never_runs_in_a_claude_session(role):
    r = hook("role_session", role, prompt="/irs:shipit 12", cwd="/tmp")
    assert r.returncode == 2 and "is a script" in r.stderr and r.stderr.strip().endswith("roles.py shipit 12")


@pytest.mark.parametrize("prompt, role", [
    ("/irs:grill chunk 3", "grill"),
    ("/irs:quick a tool", "quick"),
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
def test_an_agent_that_nobody_answers_cannot_publish(command, code, tmp_path):
    r = hook("agent_guard", "implementer", hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s")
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
@pytest.mark.parametrize("who", ["implementer", "reviewer"])
def test_an_agent_cannot_skip_the_git_hooks(command, code, who, tmp_path):
    r = hook("agent_guard", hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s", role=who)
    assert r.returncode == code


@pytest.mark.parametrize("command, code", [
    ("sleep 600; echo done", 2),
    ("cd x && sleep 5m", 2),
    ("while true; do sleep 300; done", 2),
    ("sleep 240", 0),
    ("for i in 1 2 3; do sleep 1; done", 0),
    ("grep -rn 'sleep 600' docs", 0),
    ("python3 - <<'E'\nsleep 600\nE", 0),
])
def test_a_headless_agent_never_sleeps_longer_than_its_cache(command, code, tmp_path):
    for role, wanted in (("implementer", code), ("reviewer", code), ("home", 0), (None, 0)):
        assert hook("agent_guard", role, hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s").returncode == wanted


def test_each_headless_role_of_the_contracts_cannot_publish(tmp_path):
    modes = json.loads((HOOKS.parent / "rules" / "contracts.json").read_text())["modes"].values()
    for role in {c["role"] for c in modes if c["start"] == "headless"}:
        assert hook("agent_guard", role, hook_event_name="PreToolUse", tool_input={"command": "git push"}, cwd=str(tmp_path), session_id="s").returncode == 2
    assert hook("agent_guard", "grill", hook_event_name="PreToolUse", tool_input={"command": "git commit -n -m a"}, cwd=str(tmp_path), session_id="s").returncode == 0


@pytest.mark.parametrize("command, code", [
    ("gh pr merge 7 --squash", 2),
    ("cd /a && gh pr -R me/app merge 7", 2),
    ("gh api -X PUT repos/me/app/pulls/7/merge", 2),
    ("gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'", 2),
    ("git push origin main", 2),
    ("git push origin HEAD:main", 2),
    ("git commit -n -m a", 2),
    ("git push origin t-1-main-page", 0),
    ("git push -u origin t-1-x && git log origin/main", 0),
    ("gh pr create --title a --body 'please merge'", 0),
    ("gh pr comment 7 --body 'ready to merge'", 0),
    ("git commit -m 'how to push to main'", 0),
    ("git merge origin/main", 0),
])
def test_an_agent_of_the_app_can_push_a_branch_and_never_merges(command, code, tmp_path):
    r = hook("agent_guard", "home", hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s")
    assert r.returncode == code, r.stderr


@pytest.mark.parametrize("command, code", [("git push -u origin work-a", 2), ("git add a; gh pr create --title a", 2), ("python3 act.py build x \"$(cat <<'EOF'\ngit push\nEOF\n)\"", 0), ("gh pr view 7", 0)])
def test_the_agent_of_a_work_chat_publishes_only_with_a_build(command, code, tmp_path):
    r = hook("agent_guard", "home", {"IRS_NO_PUSH": "1"}, hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s")
    assert r.returncode == code and (not code or "act.py build" in r.stderr)


@pytest.mark.parametrize("command, code", [("gh pr merge 7", 2), ("git push origin HEAD:main", 2), ("git commit -n -m a", 2), ("git push -u origin plan-chunk-2 && gh pr create --title a", 0), ("sleep 600", 0)])
def test_the_chat_of_a_planning_session_never_merges_and_still_opens_its_plan_pr(command, code, tmp_path):
    r = hook("agent_guard", "ready", {"IRS_HOME_CHAT": "1"}, hook_event_name="PreToolUse", tool_input={"command": command}, cwd=str(tmp_path), session_id="s")
    assert r.returncode == code, r.stderr


@pytest.mark.parametrize("role, env, tool, given, code", [
    ("home", {}, "navigate", {"url": "https://github.com/me/app/pull/7"}, 2),
    ("home", {"IRS_NO_EDIT": "1"}, "navigate", {"url": "GitHub.com/me/app"}, 2),
    ("ready", {"IRS_HOME_CHAT": "1"}, "browser_batch", {"actions": [{"name": "navigate", "input": {"url": "https://github.dev/me/app"}}]}, 2),
    ("home", {}, "javascript_tool", {"text": "a()\nlocation = 'https://github.com'"}, 2),
    ("home", {"IRS_NO_EDIT": "1"}, "navigate", {"url": "https://example.com"}, 0),
    ("home", {}, "computer", {"action": "left_click", "coordinate": [1, 2]}, 0),
    (None, {}, "navigate", {"url": "https://github.com"}, 0),  # a session of the owner with no app
])
def test_a_chat_of_the_app_never_uses_github_in_a_browser(role, env, tool, given, code):
    name = f"mcp__claude-in-chrome__{tool}"
    assert re.fullmatch(json.loads((HOOKS / "hooks.json").read_text())["hooks"]["PreToolUse"][0]["matcher"], name)  # Claude Code sends the call to the hook
    r = hook("agent_guard", role, env, hook_event_name="PreToolUse", tool_name=name, tool_input=given)
    assert r.returncode == code, r.stderr


def test_each_hook_file_exists_and_each_one_is_used():
    text = (HOOKS / "hooks.json").read_text()
    json.loads(text)
    assert all(p.name in text for p in HOOKS.glob("*.py")) and text.count("/hooks/") == len(list(HOOKS.glob("*.py")))


@pytest.mark.parametrize("skill", ["grill", "architecture", "research", "ready", "implementme", "retro", "quick"])
def test_each_typed_skill_needs_its_own_session(skill):
    assert hook("role_session", None, prompt=f"/irs:{skill}", cwd="/tmp").returncode == 2 and hook("role_session", skill, prompt=f"/irs:{skill}", cwd="/tmp").returncode == 0


@pytest.mark.parametrize("role, command, code", [
    ("check-agent", "gh api -X PUT repos/me/app/pulls/7/merge", 2),
    ("implementer", "gh api graphql -f query='mutation { mergePullRequest }'", 2),
    ("check-agent", "gh api repos/me/app/issues -f title=x", 2),
    ("check-agent", "gh api repos/me/app/actions/jobs/1/logs", 0),
    ("check-agent", 'gh api -X "DELETE" repos/me/app/git/refs/heads/x', 2),
    ("check-agent", "gh api --method 'POST' repos/me/app/issues", 2),
    ("check-agent", 'gh api --method="PATCH" repos/me/app', 2),
    ("check-agent", 'gh api -X "GET" repos/me/app', 0),
    ("reviewer", 'grep -rn "gh pr merge" skills', 2),  # owner: a blocked search for these words is accepted
    ("implementer", "grep -rn 'gh api repos/me/app/pulls/7/merge' docs", 2),
    ("check-agent", 'bash -c "gh pr merge 7 --squash"', 2),
    ("implementer", "sh -c 'cd /a && gh api -X PUT repos/me/app/pulls/7/merge'", 2),
    ("check-agent", 'echo "$(gh pr merge 7)"', 2),
    ("implementer", "gh api \\\n  -X PUT \\\n  repos/me/app/pulls/7/merge", 2),
    ("check-agent", "gh api repos/me/app/issues \\\n  -f title=x", 2),
    ("check-agent", "gh api \\\n  repos/me/app/actions/jobs/1/logs", 0),
    ("check-agent", 'gh api "repos/me/app/issues?a=1&b=2" -f title=x', 2),
    ("check-agent", "gh api 'repos/me/app/issues?a=1&b=2' --method POST", 2),
    ("implementer", 'gh api "repos/me/app/pulls/7?a=1&b=2/merge"', 2),
    ("check-agent", 'gh api "repos/me/app/issues?a=1&b=2"', 0),
    ("check-agent", "gh api repos/me/app && rm -f x", 0),
    ("implementer", 'gh api -X PUT "repos/me/app/pulls/7/merge"', 2),
    ("check-agent", "gh pr --repo=me/app merge 7", 2),
    ("implementer", "gh pr -Rme/app merge 7", 2),
    ("check-agent", "gh api -iX DELETE repos/me/app/git/refs/heads/x", 2),
    ("check-agent", 'gh api repos/me/app "-XDELETE"', 2),
    ("check-agent", "gh api repos/me/app '-f' t=1", 2),
    ("check-agent", "gh api -i repos/me/app", 0),
    ("check-agent", "# it's\ngh api 'repos/x?a=1&b=2' -f t=x", 2),
    ("check-agent", "echo don\\'t; gh api 'repos/x?a=1&b=2' -f t=x", 2),
    ("check-agent", "gh api repos/x?a=1\\&b=2 -f x=1", 2),
    ("check-agent", "gh workflow run deploy.yml", 2),
    ("check-agent", "gh secret set A --body b", 2),
    ("check-agent", "gh pr review 7 --approve", 2),
    ("check-agent", 'bash -c "gh release create v1"', 2),
    ("check-agent", "gh run view 1 --log-failed; gh pr checks 7; gh pr view 7", 0),
    ("implementer", "gh issue view 7", 0),
    ("implementer", "gh pr -R me/app merge 7", 2),
])
def test_an_agent_cannot_merge_or_write_with_gh_api(role, command, code):
    hook = Path(__file__).parent.parent / "hooks" / "agent_guard.py"
    data = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    assert subprocess.run([sys.executable, str(hook)], input=data, text=True, capture_output=True, env={**os.environ, "IRS_ROLE": role}).returncode == code
