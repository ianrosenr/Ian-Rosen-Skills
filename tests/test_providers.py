"""Free tests: shipit runs on another provider than the default one, and its limits hold there. They use the fake `codex` of build_world.py.

Run: uv run --with pytest pytest tests/test_providers.py
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHIPIT = ROOT / "skills" / "shipit"
sys.path.insert(0, str(SHIPIT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import agents  # noqa: E402
import provider_codex  # noqa: E402
import providers  # noqa: E402
import roles  # noqa: E402
import run_report  # noqa: E402
import sessions  # noqa: E402
import settings  # noqa: E402
from build_world import CLEAN, CODE, FAKES, HOOKS_LIST, World  # noqa: E402
from contracts import MODES, rules_text, session_env  # noqa: E402
from shell import Stop  # noqa: E402

HEADLESS = [m for m, c in MODES.items() if c["start"] == "headless"]
PRICE = {"input": 2.0, "cached": 0.5, "output": 10.0}


def value(args, key):
    """The value of `-c key=...` in a codex command, as Python data. The form is JSON with `=` after each key."""
    text = next(a.split("=", 1)[1] for a in args if a.startswith(f"{key}="))
    return json.loads(re.sub(r'("(?:[^"\\]|\\.)*")=', r"\1:", text))


@pytest.fixture
def codex(monkeypatch, tmp_path):
    """The owner chose Codex, and the home folder is a temporary one."""
    monkeypatch.setenv("IRS_PROVIDER", "codex")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)


# ---------------------------------------------------------------- a whole build


def test_a_whole_item_is_built_on_codex_with_no_claude_program(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider="codex")
    r = w.build()
    assert (r["state"], r["result"], r["pr"]) == ("pr", "clean after round 1", "20"), w.out
    assert w.labels() == ["impl-1", "review-1"] and not (tmp_path / "claude-ran").exists()
    state = json.loads((w.R / "state.json").read_text())
    assert {s["provider"] for s in state["sessions"]} == {"codex"} and sorted(s["id"] for s in state["sessions"]) == ["id-impl-1", "id-review-1", "id-security-1"]
    for call, mode in zip([*w.calls(), *w.security_calls()], ("implementer-build", "reviewer-round1", "security-reviewer"), strict=True):
        a, c = call["args"], MODES[mode]
        assert a[:2] == ["exec", "--json"] and a[-1] == "-" and a[a.index("-m") + 1] == providers.model(c["level"], "codex") and "--dangerously-bypass-approvals-and-sandbox" not in a
        assert Path(value(a, "model_instructions_file")).read_text() == rules_text(mode) and call["role"] == c["role"] and call["env"]["GIT_CONFIG_VALUE_0"] == "/an-agent-never-pushes-shipit-does"
    saved = json.loads((w.R / "session-impl-1.json").read_text())
    assert (saved["provider"], saved["session_id"], saved["result"], saved["is_error"]) == ("codex", "id-impl-1", "ok", False)
    report = (w.R / "report.md").read_text()
    assert "| agent types | headless sessions of Codex, each" in report and "cost.py cannot read the session files of Codex" in report
    assert "The cost is not complete" not in report and "| impl-1 | not known |" not in report  # rules/providers.json has the prices
    assert "cost that is not known" not in w.out


def test_with_no_choice_the_default_provider_runs_as_before(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    assert w.build()["result"] == "clean after round 1", w.out
    state = json.loads((w.R / "state.json").read_text())
    assert {s["provider"] for s in state["sessions"]} == {"claude"} and all(c["args"][0] == "-p" for c in w.all_calls())
    assert json.loads((w.R / "session-impl-1.json").read_text())["provider"] == "claude" and "sessions of Claude, each" in (w.R / "report.md").read_text()


# ---------------------------------------------------------------- a switch between a session and its resume


def test_a_session_is_resumed_by_the_program_that_started_it_after_a_switch(tmp_path):
    """The first session gives no JSON. The owner changes the provider while it runs. shipit asks the same session again, and each later session is of the new provider."""
    w = World(tmp_path, {"impl-1": {**CODE, "answer": None, "resumed": CODE["answer"]}, "review-1": CLEAN}, provider="claude")
    (tmp_path / "bin" / "codex").write_text(FAKES["codex"])
    claude = tmp_path / "bin" / "claude"
    switch = 'if label == "impl-1" and not resumed:\n    (tmp / ".config" / "shipit" / "provider").write_text("codex\\n")\n'
    claude.write_text(claude.read_text().replace('(tmp / f"at-{label}").touch()\n', switch + '(tmp / f"at-{label}").touch()\n'))
    assert w.build()["result"] == "clean after round 1", w.out
    programs = {c["label"] + ("+" if c["resumed"] else ""): "codex" if c["args"][0] == "exec" else "claude" for c in w.all_calls()}
    assert programs == {"impl-1": "claude", "impl-1+": "claude", "security-1": "codex", "review-1": "codex"}
    again = next(c for c in w.calls() if c["resumed"])["args"]
    assert again[again.index("--resume") + 1] == "id-impl-1"
    assert [(s["label"], s["provider"]) for s in json.loads((w.R / "state.json").read_text())["sessions"]][:2] == [("impl-1", "claude"), ("impl-1", "claude")]


def test_an_old_record_with_no_provider_is_a_session_of_the_default_one(monkeypatch, tmp_path, codex):
    calls = []
    monkeypatch.setattr(agents, "headless", lambda wt, mode, prompt, out, added, resume, provider, on_full: calls.append((resume, provider)) or (True, "", {}))
    state = type("State", (dict,), {"save": lambda self: None})({"agents": {"impl-1": {"mode": "implementer-build", "added": [], "before": ""}}, "sessions": [{"label": "impl-1", "id": "abc"}]})
    monkeypatch.setattr(agents, "repo_state", lambda wt: {})
    monkeypatch.setattr(agents, "new_files", lambda wt: {})
    agents.Agents(tmp_path, tmp_path, state, lambda: False, print).ask("impl-1", "again")
    assert calls == [("abc", "claude")] and providers.current() == "codex"


def test_a_resume_says_why_it_cannot_run_when_its_program_is_gone(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    ok, said, stats = sessions.headless(tmp_path, "implementer-build", "again", tmp_path / "s.json", resume="abc", provider="codex")
    assert not ok and stats == {} and "`codex` of Codex is not installed" in said and "only it can continue the session" in said


# ---------------------------------------------------------------- the limits


@pytest.mark.parametrize("mode", HEADLESS)
def test_the_sandbox_of_codex_follows_the_tools_of_the_contract(mode, tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    args, tools = provider_codex.limits(mode, tmp_path, [tmp_path / "missing"]), set(MODES[mode]["tools"])
    profile, top = value(args, "permissions.shipit"), os.path.realpath(tmp_path)
    assert value(args, "default_permissions") == "shipit" and value(args, "web_search") == ("live" if tools & {"WebSearch", "WebFetch"} else "disabled")
    assert value(args, "projects")[top] == {"trust_level": "untrusted"}
    if "Bash" in tools:  # it commits, so it can write the git folder, and it installs test tools
        assert profile["extends"] == ":workspace" and profile["filesystem"][f"{top}/.git"] == "write" and profile["network"] == {"enabled": True}
        assert not any("missing" in f for f in profile["filesystem"])
    else:  # the security reviewer: text in the change cannot make it act
        assert mode == "security-reviewer" and profile == {"extends": ":read-only", "network": {"enabled": False}}


def test_a_worktree_can_commit_in_the_sandbox_of_codex(tmp_path):
    """The git folder of a worktree is outside its own folder."""
    for cmd in (["git", "init", "-q", "main"], ["git", "-C", "main", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "start"], ["git", "-C", "main", "worktree", "add", "-q", "../wt"]):
        subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    folders = value(provider_codex.limits("implementer-build", tmp_path / "wt", [tmp_path / "wt"]), "permissions.shipit")["filesystem"]
    main = os.path.realpath(tmp_path / "main")
    assert {f"{main}/.git", f"{main}/.git/worktrees/wt", os.path.realpath(tmp_path / "wt")} <= set(folders)


def test_the_hook_of_codex_gets_the_shell_and_the_edit_tool():
    """The matcher that each client of Codex needs (the app has its own client). Codex 0.166.0 names its edit tool `apply_patch`, and the shell `Bash`."""
    matcher = provider_codex.HOOK["hooks.PreToolUse"][0]["matcher"]
    assert matcher == provider_codex.HOOKED == "^(Bash|apply_patch)$"


@pytest.mark.parametrize("mode, blocked", [("reviewer-round1", True), ("security-reviewer", True), ("quick-check", True), ("home-lead", True), ("home-work", True), ("implementer-build", False), ("home-chat", False)])
def test_the_hook_blocks_the_edit_tool_of_codex_for_a_mode_that_never_edits(mode, blocked, codex):
    given = {"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: x.py\n+x\n*** End Patch"}}  # what Codex 0.166.0 gives a hook
    r = subprocess.run(provider_codex.HOOK["hooks.PreToolUse"][0]["hooks"][0]["command"], shell=True, input=json.dumps(given), env=session_env(mode, "codex"), capture_output=True, text=True)
    assert r.returncode == (2 if blocked else 0) and ("never changes a file" in r.stderr) == blocked, r.stderr


@pytest.mark.parametrize("command, blocked", [("git push origin x", True), ("gh pr create --fill", True), ("git commit --no-verify -m x", True), ("git commit -m 'add x'", False)])
def test_the_hook_of_a_codex_session_blocks_a_push_a_pr_and_a_skipped_hook(command, blocked, codex):
    hook = provider_codex.HOOK["hooks.PreToolUse"][0]
    given = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}  # what Codex 0.166.0 gives a hook
    r = subprocess.run(hook["hooks"][0]["command"], shell=True, input=json.dumps(given), env=session_env("implementer-build"), capture_output=True, text=True)
    assert r.returncode == (2 if blocked else 0) and ("implementer never" in r.stderr) == blocked


def test_a_codex_session_loads_no_file_and_no_config_of_the_owner(tmp_path, codex):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider="codex")
    w.build()
    a = w.calls()[0]["args"]
    assert {"--ignore-user-config", "--ignore-rules"} <= set(a) and value(a, "project_doc_max_bytes") == 0 and value(a, "approval_policy") == "never"
    assert value(a, "features.plugins") is False and value(a, "features.apps") is False
    assert "agent_guard.py" in value(a, "hooks.PreToolUse")[0]["hooks"][0]["command"]
    assert value(a, "hooks.state") == {"flags:0": {"trusted_hash": "sha256:ours"}} and not any("bypass" in x for x in a)  # only the hook of shipit is approved


def test_no_codex_session_starts_when_codex_does_not_accept_the_guard(tmp_path, codex):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider="codex")
    w.env["UNTRUSTED"] = "1"
    w.build()
    assert w.all_calls() == [] and "does not accept the hook" in w.out


AGENT = """#!/usr/bin/env python3
import json, os, sys, time
""" + HOOKS_LIST.replace("%", "%%") + """from pathlib import Path
folder = Path(os.environ["HOME"]) / ".codex" / "sessions" / "2026" / "12" / "28"
folder.mkdir(parents=True, exist_ok=True)
print(json.dumps({"type": "thread.started", "thread_id": "abc"}), flush=True)
total = {"input_tokens": %d, "cached_input_tokens": 0, "output_tokens": 0}
(folder / "rollout-2026-12-28T00-00-00-abc.jsonl").write_text(json.dumps({"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": total}}}) + "\\n")
time.sleep(%d)
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "done"}}))
print(json.dumps({"type": "turn.completed", "usage": total}))
"""


def agent(tmp_path, monkeypatch, tokens, sleep, price=PRICE):
    """A session of a fake codex that reports `tokens` input tokens and then works for `sleep` seconds."""
    (tmp_path / "bin").mkdir()
    for name, text in (("codex", AGENT % (tokens, sleep)), ("caffeinate", "#!/bin/sh\n")):
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    monkeypatch.setattr(provider_codex, "POLL", 0.1)
    model = providers.model("standard", "codex")
    monkeypatch.setitem(providers.PROVIDERS["codex"], "usd_per_million", {model: price} if price else {})
    subprocess.run(["git", "init", "-q", str(tmp_path / "app")], check=True)
    return sessions.headless(tmp_path / "app", "learn-writer", "write", tmp_path / "run" / "session.json")


def test_a_codex_session_stops_at_the_cost_limit_of_its_contract(tmp_path, monkeypatch, codex):
    start = time.monotonic()
    ok, said, stats = agent(tmp_path, monkeypatch, 600_000, 60)  # 1.20 USD, and the limit of this mode is 1 USD
    assert not ok and time.monotonic() - start < 30 and said == stats["stopped"] == "it reached its limit of 1 USD"
    assert (stats["usd"], stats["provider"]) == (1.2, "codex") and json.loads((tmp_path / "run" / "session.json").read_text())["session_id"] == "abc"


def test_a_codex_session_below_its_limit_ends_with_its_cost(tmp_path, monkeypatch, codex):
    ok, said, stats = agent(tmp_path, monkeypatch, 100_000, 1)
    assert ok and said == "done" and stats["usd"] == 0.2 and "stopped" not in stats and stats["tokens"] == {"input": 100_000, "cached": 0, "output": 0}


def test_a_model_with_no_price_has_no_cost_and_says_so(tmp_path, monkeypatch, codex):
    ok, said, stats = agent(tmp_path, monkeypatch, 600_000, 1, price=None)
    assert ok and "usd" not in stats and stats["no_price"] == providers.model("standard", "codex")
    assert "total_cost_usd" not in json.loads((tmp_path / "run" / "session.json").read_text())


def test_the_cost_counts_cached_tokens_at_their_own_price(monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS["codex"], "usd_per_million", {"m": PRICE})
    tokens = provider_codex.billed({"input_tokens": 1_000_000, "cached_input_tokens": 400_000, "output_tokens": 100_000}, {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0})
    assert tokens == {"input": 600_000, "cached": 400_000, "output": 100_000} and providers.usd("codex", "m", tokens) == 1.2 + 0.2 + 1.0
    assert providers.usd("codex", "other", tokens) is None


def test_a_session_that_does_not_end_is_stopped_on_codex_too(tmp_path, monkeypatch, codex):
    monkeypatch.setitem(MODES["learn-writer"], "minutes", 2 / 60)
    ok, said, stats = agent(tmp_path, monkeypatch, 1, 60, price=None)
    assert not ok and "did not end after" in said


def test_the_report_does_not_add_a_cost_that_is_not_known():
    r = {"item": "T-1", "result": "clean", "state": "pr", "reason": "", "answers": [], "implementations": [], "reviews": [], "comments": [], "events": [], "url": "u", "checks": "checks: pass", "pr": "2",
         "old_branches": [], "report": "r.md", "folder": "/f", "mode": "build", "sessions": [{"label": "impl-1", "usd": 1.5}, {"label": "review-1", "no_price": "m"}]}
    assert "- cost: $1.50 (and 1 sessions with a cost that is not known). Report: r.md" in run_report.terminal(r)


# ---------------------------------------------------------------- the setting


def ship(tmp_path, *words, path=None):
    env = {**{k: v for k, v in os.environ.items() if k != "IRS_PROVIDER"}, "HOME": str(tmp_path), **({"PATH": path} if path else {})}
    return subprocess.run([sys.executable, str(SHIPIT / "ship.py"), *words], cwd=tmp_path, env=env, capture_output=True, text=True)  # no git repo: the setting needs none


def test_one_command_changes_the_provider_of_this_mac_and_one_goes_back(tmp_path):
    (tmp_path / "bin").mkdir()
    for name in ("codex", "claude"):
        (tmp_path / "bin" / name).write_text("#!/bin/sh\n")
        (tmp_path / "bin" / name).chmod(0o755)
    path = f"{tmp_path / 'bin'}:/usr/bin:/bin"
    said = ship(tmp_path, "provider", path=path).stdout
    assert "provider: auto." in said and "Now: Claude." in said and not (tmp_path / ".config" / "shipit" / "provider").exists()
    r = ship(tmp_path, "provider", "codex", path=path)
    assert r.returncode == 0 and "provider: Codex (`codex`)" in r.stdout and (tmp_path / ".config" / "shipit" / "provider").read_text() == "codex\n"
    assert "provider: Codex" in ship(tmp_path, "provider", path=path).stdout
    assert "provider: Claude" in ship(tmp_path, "provider", "claude", path=path).stdout and (tmp_path / ".config" / "shipit" / "provider").read_text() == "claude\n"
    assert "provider: auto." in ship(tmp_path, "provider", "auto", path=path).stdout and (tmp_path / ".config" / "shipit" / "provider").read_text() == "auto\n"


def test_an_unknown_provider_and_a_program_that_is_not_installed_are_clear_errors(tmp_path):
    r = ship(tmp_path, "provider", "gemini")
    assert r.returncode == 1 and "shipit does not know the provider `gemini`. It knows: claude, codex" in r.stdout
    r = ship(tmp_path, "provider", "codex", path="/usr/bin:/bin")
    assert r.returncode == 1 and "The program `codex` of Codex is not installed on this Mac" in r.stdout and not (tmp_path / ".config").exists()


def test_the_settings_line_names_the_provider(tmp_path, codex):
    assert settings.line(tmp_path).endswith(", provider codex")
    with pytest.raises(Stop):
        settings.parse(["provider", "gemini"])


# ---------------------------------------------------------------- the typed skills


def typed(monkeypatch, *words):
    calls = []
    monkeypatch.setattr(roles, "update_plugin", lambda: None)
    monkeypatch.setattr(roles.providers, "missing", lambda provider=None: "")
    monkeypatch.setattr(roles.os, "execvpe", lambda name, args, env: calls.append((name, args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", *words])
    roles.main()
    return calls[0]


def test_a_typed_skill_starts_in_codex_with_the_text_of_the_skill(monkeypatch, codex):
    name, args, env = typed(monkeypatch, "grill", "chunk", "3")
    text = value(args, "developer_instructions")
    assert name == "codex" and args[0] == "codex" and args[-1] == "Start grill. chunk 3" and env["IRS_ROLE"] == "grill" and "/irs:grill chunk 3" not in args
    assert args[args.index("-m") + 1] == providers.model("strong", "codex") and args[args.index("-a") + 1] == "on-request" and value(args, "approvals_reviewer") == "auto_review" and "projects" not in " ".join(a.split("=")[0] for a in args)
    assert text.startswith("\n# grill\n") and "name: grill" not in text and f"This skill's directory: {ROOT / 'skills' / 'grill'}\n" in text


def test_a_typed_talk_starts_in_codex_with_its_rules(monkeypatch, codex):
    name, args, env = typed(monkeypatch, "retro", "T-3")
    text = value(args, "developer_instructions")
    assert name == "codex" and args[-1] == "Start retro. T-3" and text.startswith(rules_text("retro")) and "\n# Input\nskills: " in text
    assert value(args, "permissions.shipit")["extends"] == ":workspace"


def test_only_the_web_modes_get_the_web_search_of_codex(monkeypatch, codex):
    assert value(typed(monkeypatch, "research", "x")[1], "web_search") == "live" and value(typed(monkeypatch, "grill")[1], "web_search") == "disabled"


def test_a_typed_skill_says_when_the_program_is_not_installed(monkeypatch, codex, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(roles, "update_plugin", lambda: None)
    monkeypatch.setattr(sys, "argv", ["roles.py", "grill"])
    with pytest.raises(SystemExit, match="`codex` of Codex is not installed"):
        roles.main()


def test_the_skills_update_needs_no_claude_program_on_codex(monkeypatch, codex, tmp_path):
    """git updates the clone of the skills."""
    calls = []
    clone = tmp_path / "skills-clone"
    (clone / "skills" / "shipit").mkdir(parents=True)
    (clone / "skills" / "shipit" / "ship.py").touch()
    (clone / "skills" / "shipit" / "roles.py").touch()
    monkeypatch.setattr(roles, "CLONE", clone / "skills" / "shipit" / "roles.py")
    monkeypatch.setattr(roles.subprocess, "run", lambda cmd, **more: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    assert roles.update_plugin() == clone and calls == [["git", "-C", str(clone), "pull", "--ff-only", "--quiet"]]


# ---------------------------------------------------------------- the rule of CLAUDE.md


def test_each_provider_has_an_adapter_with_the_same_functions():
    for name in providers.PROVIDERS:
        adapter = providers.adapter(name)
        assert adapter.NAME == name and adapter.MARK and all(callable(getattr(adapter, f)) for f in ("env", "headless", "typed", "transcript"))
        assert set(providers.PROVIDERS[name]["models"]) == {"strong", "standard"}


def test_only_an_adapter_and_the_provider_table_name_a_provider():
    """State folders stay under ~/.claude (docs/providers.md). cost.py reads the session files of one program. contracts.py keeps old names for home/."""
    allowed = {"ahead.py": 1, "run_lock.py": 1, "automerge.py": 1, "cost.py": 4, "contracts.py": 3}
    names = "|".join([*providers.PROVIDERS, *(x for p in providers.PROVIDERS.values() for x in (p["name"], *p["models"].values()))])
    for file in [*SHIPIT.glob("*.py"), *(ROOT / "skills" / "quick").glob("*.py"), *(ROOT / "skills" / "research").glob("*.py")]:
        if not file.name.startswith("provider_"):
            hits = [row for row in file.read_text().splitlines() if re.search(rf"\b({names})\b", row)]
            assert len(hits) <= allowed.get(file.name, 0), (file.name, hits)
    for file in [ROOT / "rules" / "contracts.json", *(ROOT / "skills").glob("*/SKILL.md")]:
        head = file.read_text().split("\n---\n")[0] if file.suffix == ".md" else file.read_text()
        assert not re.search(r"(?m)^model:", head) and '"model"' not in head, file


def test_agents_md_is_the_same_file_as_claude_md():
    assert (ROOT / "AGENTS.md").is_symlink() and os.readlink(ROOT / "AGENTS.md") == "CLAUDE.md" and "provider" in (ROOT / "AGENTS.md").read_text()
