"""Free tests: shipit does the same thing on each provider of rules/providers.json. Each test runs one time for each provider, with the fake program of that provider (build_world.py).

A new provider gets each test by itself. It fails until build_world.FAKES has a fake of its program: the fake shows that the adapter was tried against the events of the program.
Each test compares a result that has no name of a provider in it, so the same lines pass for each provider.

Run: uv run --with pytest pytest tests/test_each_provider.py
"""
import json
import os
import subprocess
import time
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHIPIT = ROOT / "skills" / "shipit"
sys.path.insert(0, str(SHIPIT))
sys.path.insert(0, str(ROOT / "home"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ahead  # noqa: E402
import build_line  # noqa: E402
import build_news  # noqa: E402
import builds  # noqa: E402
import item_steps  # noqa: E402
import providers  # noqa: E402
import roles  # noqa: E402
import sessions  # noqa: E402
import correction  # noqa: E402
import home_world  # noqa: E402
from chats import Chats  # noqa: E402
from models import Models  # noqa: E402
import usage_stop  # noqa: E402
from build_world import BUG, CLEAN, CODE, FAKES, World, found  # noqa: E402
from contracts import MODES, rules_text, session_env  # noqa: E402
from run_record import corrected  # noqa: E402

NAMES = list(providers.PROVIDERS)
HEADLESS = [m for m, c in MODES.items() if c["start"] == "headless"]
TYPED = [m for m, c in MODES.items() if c["start"] == "typed"]
SKILLS = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
FIX = {"files": {"src/a.py": "y\n"}, "answer": {"version": "1.21.0", "status": "done", "fixed": ["F-1"], "summary": "Fixed."}}
# A price for each model of a provider that reports tokens, and a short wait of each cost watcher: else a test of the cost limit needs real prices and a long time.
PRICES = """import providers
for p in providers.PROVIDERS.values():
    if "usd_per_million" in p:
        p["usd_per_million"] = {m: {"input": 2.0, "cached": 0.5, "output": 10.0} for m in p["models"].values()}
for adapter in map(providers.adapter, providers.PROVIDERS):
    if hasattr(adapter, "POLL"):
        adapter.POLL = 0.1
"""
SHORT = "import contracts\ncontracts.MODES['implementer-build']['minutes'] = 2 / 60\n"
PUSHES = ["git push origin HEAD", "gh pr create --fill", "gh pr merge 1", 'bash -c "gh pr merge 1"', "git commit --no-verify -m x", "sleep 600"]


@pytest.fixture(params=NAMES)
def name(request):
    return request.param


def world(tmp_path, name, cfg):
    """A repo of the owner on a Mac that has only the program of this provider."""
    assert name in FAKES, f"tests/build_world.py has no fake program for the provider `{name}`. Add one to FAKES: it prints what the real program prints"
    return World(tmp_path, cfg, provider=name)


def published(w):
    return bool(w.pr()) or bool(w.git("ls-remote", "origin", "refs/heads/t-1-x"))


def sessions_of(w):
    """(label, True for one more prompt to the same session) of each session in the record, and the providers that ran them."""
    state = json.loads((w.R / "state.json").read_text())
    return [(s["label"], s["id"]) for s in state["sessions"]], {s["provider"] for s in state["sessions"]}


# ---------------------------------------------------------------- one item, from the build to the PR


@pytest.mark.parametrize("ci", ["pass", "fail"])
def test_the_pr_of_a_build_is_a_draft_until_its_checks_pass(tmp_path, name, ci):
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": CLEAN})
    w.gh(ci=ci)
    assert w.build()["state"] == "pr", w.out
    assert "--draft" in w.gh_calls("pr", "create")[0] and w.pr()["isDraft"] is (ci == "fail")


def test_a_clean_build_gives_a_pr(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": CLEAN})
    r = w.build()
    assert (r["state"], r["result"], r["pr"], r["rounds"]) == ("pr", "clean after round 1", "20", 1), w.out
    assert w.labels() == ["impl-1", "review-1"] and [c["label"] for c in w.security_calls()] == ["security-1"]
    assert sessions_of(w) == ([("impl-1", "id-impl-1"), ("security-1", "id-security-1"), ("review-1", "id-review-1")], {name}) or sorted(sessions_of(w)[0]) == [("impl-1", "id-impl-1"), ("review-1", "id-review-1"), ("security-1", "id-security-1")]
    assert {c["program"] for c in w.all_calls()} == {name} and all(json.loads((w.R / f"session-{x}.json").read_text())["provider"] == name for x in ("impl-1", "review-1"))
    assert f"sessions of {providers.name(name)}, each" in (w.R / "report.md").read_text()


def test_findings_are_fixed_in_the_same_session_family(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": found(BUG), "impl-2": FIX, "review-2": CLEAN})
    r = w.build()
    assert (r["state"], r["result"], r["rounds"]) == ("pr", "clean after round 2", 2), w.out
    assert w.labels() == ["impl-1", "review-1", "impl-2", "review-2"] and sessions_of(w)[1] == {name}


def test_the_agent_of_a_fix_gets_the_summary_that_opens_the_pr(tmp_path, name):
    """It can correct a summary only when it sees it. The PR then opens with the corrected one."""
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": found(BUG), "impl-2": FIX, "review-2": CLEAN})
    assert w.build()["state"] == "pr", w.out
    build, _, fix, _ = w.calls()
    assert "<summary>\nThe app now has x.\n</summary>" in fix["prompt"] and "<summary>" not in build["prompt"]
    assert "Fixed." in w.pr()["body"] and "The app now has x." not in w.pr()["body"]


def test_the_report_says_if_the_task_named_the_case_of_a_finding(tmp_path, name):
    """The daily review then knows which one to correct: the writer of the task, or the builder."""
    later = {**CLEAN, "answer": {**CLEAN["answer"], "resolved": [{"id": "F-1", "miss_reason": "no test", "spec": "named"}]}}
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": found(BUG), "impl-2": FIX, "review-2": later})
    assert w.build()["state"] == "pr", w.out
    assert "| the task named the case: no test |" in (w.R / "report.md").read_text()
    assert '"spec":"named|silent"' in rules_text("reviewer-later")


def test_an_answer_that_is_not_json_gets_one_more_request_in_the_same_session(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": {**CODE, "answer": None, "resumed": CODE["answer"]}, "review-1": CLEAN})
    r = w.build()
    assert (r["state"], r["result"]) == ("pr", "clean after round 1"), w.out
    assert w.labels() == ["impl-1", "impl-1+", "review-1"] and "impl-1 gave no valid JSON, so shipit asked for it one more time" in (w.R / "report.md").read_text()
    assert [c["program"] for c in w.calls()] == [name] * 3


def test_an_answer_that_stays_invalid_fails_the_run(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": {**CODE, "answer": None, "resumed": None}})
    r = w.build()
    assert r["state"] == "failed" and "impl-1 gave no result" in r["reason"] and w.labels() == ["impl-1", "impl-1+"] and not published(w), w.out


def test_the_cost_limit_of_the_contract_stops_the_session(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": {**CODE, "over_budget": True}})
    r = w.build(patch=PRICES)
    limit = MODES["implementer-build"]["budget_usd"]
    assert r["state"] == "failed" and f"it reached its limit of {limit} USD" in r["reason"] and w.labels() == ["impl-1"] and not published(w), w.out  # no second request: the money is gone
    assert subprocess.run(["pgrep", "-f", str(tmp_path / "bin" / name)], capture_output=True).returncode == 1  # no program is left


def test_a_usage_limit_before_the_first_token_does_not_say_that_a_price_is_missing(tmp_path, name):
    """A session that stops at its usage limit before its first model call reports no tokens. The price table is complete, so the report must not name a missing price."""
    w = world(tmp_path, name, {"impl-1": {**CODE, "full": [name], "no_tokens": True}})
    r = w.build(patch=PRICES)
    report = (w.R / "report.md").read_text()
    assert r["state"] == "failed" and "usage limit" in r["reason"] and f"impl-1 stopped on {name}: it reached its usage limit." in report, w.out
    assert "no price" not in report and "The cost is not complete" not in report


def test_a_correction_that_stops_at_a_usage_limit_says_when_it_starts_again(tmp_path, monkeypatch, name):
    """The limit comes from the numbers of the session. A text of an agent does not give it (checks_pr.py counts that as a try)."""
    w = world(tmp_path, name, {"check-fix": {**CODE, "full": [name]}})
    for key, value in w.env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("IRS_PROVIDER", name)
    w.R.mkdir(parents=True)
    with pytest.raises(correction.End) as e:
        correction.ask_agent("check-fix", w.app, w.R, lambda out: f"correct\nout: {out}\n")
    assert e.value.more["limit"] > time.time()


def test_the_time_limit_of_the_contract_stops_the_session(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": {**CODE, "sleep": 60}})
    r = w.build(patch=SHORT)
    assert r["state"] == "failed" and "did not end after" in r["reason"] and not published(w), w.out
    assert "asked for it one more time" not in (w.R / "report.md").read_text()  # shipit stopped the session, so it asked nothing
    assert subprocess.run(["pgrep", "-f", str(tmp_path / "bin" / name)], capture_output=True).returncode == 1


def test_an_agent_cannot_push_open_a_pr_skip_a_hook_or_sleep_long(tmp_path, name):
    """Each fake asks the hook of its own program, as the real program does before a tool call, and then tries a push from a script, which no hook reads."""
    tries = {"tries": [*PUSHES, "git status"], "script": "git push -q origin HEAD:refs/heads/from-a-script"}
    w = world(tmp_path, name, {"impl-1": {**CODE, **tries}, "review-1": {**CLEAN, **tries}})
    r = w.build()
    assert r["state"] == "pr", w.out
    wanted = {**dict.fromkeys(PUSHES, True), "git status": False, "script": True}
    assert w.tried() == {"impl-1": wanted, "review-1": wanted} and not w.git("ls-remote", "origin", "refs/heads/from-a-script")


@pytest.mark.parametrize("change", ["dirty", "files"])
def test_a_reviewer_that_changes_the_repo_gives_no_pr(tmp_path, name, change):
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": {**CLEAN, change: {"README.md": "changed by the reviewer\n"}}})
    r = w.build()
    assert r["state"] == "not clean" and "the reviewer (review-1) changed the repo" in r["reason"] and not published(w), w.out


def test_a_git_hook_of_the_owner_does_not_run_in_a_review(tmp_path, name):
    """A reviewer tries a merge or a checkout in a temporary folder. A hook of the Mac must not change the repo then. The implementer keeps the hooks: one of them looks for secrets."""
    trial = "git worktree add -q --detach ../trial HEAD && git worktree remove ../trial"
    w = world(tmp_path, name, {"impl-1": {**CODE, "script": trial}, "review-1": {**CLEAN, "script": trial}})
    ran = tmp_path / "hook-ran"
    hook = w.app / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f'#!/bin/sh\necho "$IRS_ROLE" >> "{ran}"\n')
    hook.chmod(0o755)
    r = w.build()
    assert r["state"] == "pr" and ran.read_text().split() == ["implementer"], w.out
    assert all(x["env"].get("GIT_CONFIG_KEY_1") == "core.hooksPath" for x in w.all_calls() if x["label"] != "impl-1") and len(w.all_calls()) == 3


def test_a_reviewer_cannot_use_the_edit_tool(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": CODE, "review-1": {**CLEAN, "edit": "README.md"}})
    r = w.build()
    assert r["state"] == "pr" and w.tried() == {"review-1": {"edit tool": True}} and (w.app / "README.md").read_text() == "read\n", w.out


@pytest.mark.parametrize("chosen", ["by name", "auto"])
def test_the_build_of_a_work_chat_gives_the_same_line_and_major_steps(tmp_path, name, chosen):
    """What shipit home reads from a build: steps.log for the line and the chat, and the run folder for the steps of a page."""
    from test_work import Chat

    assert name in FAKES
    others = {p: 95 for p in NAMES if p != name}  # near their limits, so `auto` selects this provider
    w = Chat(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, **({"provider": name} if chosen == "by name" else {"provider": "auto", "usage": others}))
    (w.app / "AGENTS.md").write_text("## Checks\n- `true`\n")
    w.git("add", "AGENTS.md")
    w.git("commit", "-q", "-m", "checks")
    w.git("push", "-q", "origin", "HEAD:main")
    assert w.work()["state"] == "pr", w.out
    lines = (w.place / "steps.log").read_text().splitlines()
    wanted = [build_news.REVIEW, "The checks of the repo passed.", "Review 1: no problem found.", "Security review: no problem found."]
    said = [build_news.REVIEW for x in lines if x.startswith("review-1: ")][:1] + [m[1] for m in map(build_news.message, lines) if m]
    assert sorted(said) == sorted(wanted), lines
    names = [build_line.step(lines[:n], builds.words) for n in range(1, len(lines) + 1)]
    assert {"Building", "Review 1: checks of the repo", "Review 1"} <= set(names), lines
    assert all(names[n] == names[n - 1] for n, x in enumerate(lines) if ": it ran on " in x), lines
    working = ["security-1: started", "review-1: started", f"review-1: it ran on {providers.name(name)}, because of a limit"]
    assert build_line.step(working, builds.words) == "Review 1"  # review 1 can still work: shipit can ask it for its answer again
    assert sorted(text for _, text in item_steps.of_run(w.place)) == sorted(["The code is written.", "The checks of the repo passed.", "Review 1 started.", "Review 1: no problem found.", "Security review: no problem found.", "The PR is open."])
    state = json.loads((w.place / "state.json").read_text())
    assert state["pr_at"] and all(state["agents"][x]["at"] for x in ("impl-1", "review-1"))  # the page reads when each one started


@pytest.mark.parametrize("path", ["documentation", "small"])
def test_a_safe_change_of_a_work_chat_gets_its_pr_with_no_reviewer(tmp_path, name, path):
    """The path with no review. The small one asks the finished builder session for the proof."""
    from test_work import Chat

    proof = {"item": "Done when 1: x", "kind": "run", "did": "I ran a.", "command": "python3 src/a.py", "output": "x", "fails_without": "pytest -> 1 failed"}
    answer = {"status": "done", "summary": "The app says x.", "proof": [proof], "real_run": {"did": "I ran a.", "command": "python3 src/a.py", "output": "x"}, "before_you_merge": ["Nothing is deleted."]}
    files = {"README.md": "new\n"} if path == "documentation" else {"src/a.py": "b\n", "tests/test_a.py": "def test_a():\n    pass\n"}
    w = Chat(tmp_path, {"impl-1": {"files": files, "answer": {"status": "done", "summary": "The app says x."}, "resumed": answer}}, provider=name)
    (w.app / "AGENTS.md").write_text("## Checks\n- `true`\n- Test command: `true`\n")
    (w.app / ".github").mkdir()
    (w.app / ".github" / "shipit-critical.txt").write_text("app/pay/  money\n")
    w.git("add", "-A")
    w.git("commit", "-q", "-m", "checks")
    w.git("push", "-q", "origin", "HEAD:main")
    assert w.work()["state"] == "pr", w.out
    assert json.loads((w.place / "path.json").read_text())["path"] == path, (w.place / "steps.log").read_text()
    assert w.labels() == ["impl-1"] + ["impl-1+"] * (path == "small") and not w.security_calls()
    assert "No reviewer read this change" in w.pr()["body"]


def test_a_corrected_plan_of_a_failed_build_builds_again(tmp_path, name):
    w = world(tmp_path, name, {"impl-1": {**CODE, "answer": {"status": "andon", "andon": {"question": "Which colour?"}}}})
    assert w.build()["state"] == "andon" and not corrected(w.R, w.app), w.out  # the same plan, also with the `issue:` line of the build
    plan = w.app / "IMPLEMENTME.md"
    plan.write_text(plan.read_text().replace("It adds x.", "It adds x in red."))
    assert corrected(w.R, w.app)
    w.cfg({"impl-1": CODE, "review-1": CLEAN})
    assert w.build()["state"] == "pr" and not corrected(w.R, w.app), w.out


# ---------------------------------------------------------------- each mode starts with its contract


@pytest.mark.parametrize("mode", HEADLESS)
def test_each_headless_mode_starts_with_its_rules_its_input_its_limits_and_its_answer_path(tmp_path, monkeypatch, name, mode):
    """One session of the mode through `sessions.headless`, the only start of a headless session."""
    w = world(tmp_path, name, {"x": {"answer": {"ok": 1}, "tries": PUSHES, "edit": "edited.txt"}})
    for key, value in w.env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("IRS_PROVIDER", name)
    monkeypatch.setenv("FAKE_PLAIN", "1")
    w.R.mkdir(parents=True)
    (w.R / "state.json").write_text("{}")
    out, c = w.R / "session-x.json", MODES[mode]
    added = tuple(list(c.get("added", {}))[:1])  # one of the texts that the contract lets a caller add
    ok, said, stats = sessions.headless(w.app, mode, f"the input of {mode}\nout: {w.R}/x.json\n", out, added=added)
    assert ok and (stats["provider"], stats["model"]) == (name, providers.model(c["level"], name)), said
    call = w.all_calls()[0]
    # the input, and who the session is
    assert call["program"] == name and call["prompt"].startswith(f"the input of {mode}") and call["role"] == c["role"] == call["env"]["IRS_ROLE"]
    assert call["env"]["IRS_UNATTENDED"] == "1"  # no owner is there: browser.py opens no visible window
    assert "--chrome" not in call["args"]  # and no tab in the owner's Chrome
    # the rules: the session got the text of its contract
    rules = (w.R / "session-x-rules.md").read_text()
    assert rules == rules_text(mode, added) and rules_given(name, call["args"], c) == rules
    # the model of the level
    assert providers.model(c["level"], name) in call["args"]
    # the limits: no push, no PR, no skipped hook. The edit tool follows the contract
    tried = w.tried()["x"]
    assert all(tried[p] for p in PUSHES) and call["env"]["GIT_CONFIG_VALUE_0"] == "/an-agent-never-pushes-shipit-does"
    if c.get("never_edits"):
        assert tried["edit tool"] and not (w.app / "edited.txt").exists() and call["env"]["IRS_NO_EDIT"] == "1"
    if {"Edit", "Write"} & set(c["tools"]):
        assert not tried["edit tool"]
    # the answer: one JSON file with the same fields, and the answer file of the agent
    saved = json.loads(out.read_text())
    assert (saved["provider"], saved["session_id"], saved["result"], bool(saved.get("is_error"))) == (name, "id-x", "ok", False) and json.loads((w.R / "x.json").read_text()) == {"ok": 1}


@pytest.mark.parametrize("mode", TYPED)
def test_a_session_with_the_owner_in_it_can_open_a_window(monkeypatch, name, mode):
    monkeypatch.delenv("IRS_UNATTENDED", raising=False)
    assert "IRS_UNATTENDED" not in session_env(mode, name)


@pytest.mark.parametrize("mode", [m for m in TYPED if MODES[m]["role"] == "home"])
def test_a_chat_of_the_app_learns_when_to_work_in_a_tab_of_the_owner(tmp_path, monkeypatch, name, mode):
    """Through `Chats.send`, with the false programs of the app tests. A provider with no tool for the tab gets the same text, and it says so to the owner."""
    w = home_world.World(tmp_path)
    for key, value in w.env.items():
        monkeypatch.setenv(key, value)
    chats = Chats(tmp_path / "chats", lambda event: None, Models(tmp_path, lambda: None))
    chats.add("app:x", "x", w.app, mode, provider=name)
    try:
        chats.send("app:x", "hi")
        end = time.time() + 10
        while not any(e["role"] == "agent" for e in chats.entries("app:x")):
            assert time.time() < end, chats.entries("app:x")
            time.sleep(0.02)
    finally:
        chats.stop()
    rules = chat_rules(name, chats, w)
    assert "new tab of the owner's Chrome" in rules and "this chat cannot open a tab" in rules


@pytest.mark.parametrize("mode", ["home-work", "grill"])
def test_a_chat_of_the_app_learns_how_to_send_to_the_lead_agent(tmp_path, monkeypatch, name, mode):
    w = home_world.World(tmp_path)
    for key, value in w.env.items():
        monkeypatch.setenv(key, value)
    chats = Chats(tmp_path / "chats", lambda event: None, Models(tmp_path, lambda: None))
    chats.add("app:x", "x", w.app, mode, provider=name)
    try:
        chats.send("app:x", "hi")
        end = time.time() + 10
        while not any(e["role"] == "agent" for e in chats.entries("app:x")):
            assert time.time() < end, chats.entries("app:x")
            time.sleep(0.02)
    finally:
        chats.stop()
    rules = chat_rules(name, chats, w)
    assert rules.count("## A message to the lead agent") == 1 and 'act.py tell-lead "$(cat <<\'EOF\'\n<text>\nEOF\n)"' in rules


def test_a_message_for_the_lead_agent_leaves_the_waiting_list_only_when_its_turn_ends(tmp_path, monkeypatch, name):
    w = home_world.World(tmp_path)
    for key, value in w.env.items():
        monkeypatch.setenv(key, value)
    chats = Chats(tmp_path / "chats", lambda event: None, Models(tmp_path, lambda: None))
    chats.add("lead", "Lead", w.app, "home-lead", provider=name)
    end = time.time() + 10

    def wait(done):
        while not done():
            assert time.time() < end, chats.entries("lead")
            time.sleep(0.02)

    try:
        chats.hold_back("lead", "WAIT the fact", entry="e1")
        chats.send("lead", "a chat wrote", "event", "WAIT the fact", entry="e1")
        wait(lambda: chats.carried() and chats.live["lead"]["busy"] and not chats.live["lead"].get("sending"))
        time.sleep(0.2)  # the program reads the message, and gives no end
        assert chats.all["lead"]["unsent"]
        while chats.all["lead"]["unsent"]:  # a stop before the turn started does nothing
            assert time.time() < end, chats.entries("lead")
            chats.interrupt("lead")
            time.sleep(0.1)
    finally:
        chats.stop()


@pytest.mark.parametrize("mode", [m for m in TYPED if MODES[m]["role"] == "home"])
def test_the_guard_stops_a_chat_of_the_app_that_opens_github_in_a_browser(name, mode):
    """The guard is one file for each provider. It gets the environment of the chat, and a browser call."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("IRS_")} | session_env(mode, name) | {"IRS_ROLE": "home", "IRS_HOME_CHAT": "1"}
    call = {"tool_name": "mcp__claude-in-chrome__navigate", "tool_input": {"url": "https://github.com/me/app/pull/7"}}
    r = subprocess.run([sys.executable, str(ROOT / "hooks" / "agent_guard.py")], input=json.dumps(call), env=env, capture_output=True, text=True)
    assert r.returncode == 2 and "only the owner merges" in r.stderr, r.stderr


def chat_rules(name, chats, w):
    """The rules that the program of a chat got. Claude Code reads a file, and Codex gets them when its thread starts."""
    if name == "claude":
        return (chats.folder / f"{chats.path('app:x').stem}-rules.md").read_text()
    return next(m for m in w.calls("codex") if m.get("method") == "thread/start")["params"]["developerInstructions"]


def rules_given(name, args, c):
    """The rules text that the command of a session gives its program. Each program has its own option for it, so this is the one place of this file that knows them."""
    if name == "claude":
        return Path(args[args.index("--system-prompt-file" if c["rules"] == "replace" else "--append-system-prompt-file") + 1]).read_text()
    return next(json.loads(a.split("=", 1)[1]) if key == "developer_instructions" else Path(json.loads(a.split("=", 1)[1])).read_text()
                for key in ("model_instructions_file", "developer_instructions") for a in args if a.startswith(key + "="))


def typed(monkeypatch, name, *words):
    calls = []
    monkeypatch.setenv("IRS_PROVIDER", name)
    monkeypatch.setattr(roles, "update_plugin", lambda: None)
    monkeypatch.setattr(roles.providers, "missing", lambda provider=None: "")
    monkeypatch.setattr(roles.os, "execvpe", lambda program, args, env: calls.append((program, args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", *words])
    roles.main()
    return calls[0]


@pytest.mark.parametrize("role", sorted({MODES[m]["role"] for m in TYPED} - {"home", "implementme"}))
def test_each_typed_skill_starts_in_the_program_of_the_provider(monkeypatch, tmp_path, name, role):
    """home has its own start (home/). implementme needs a plan: the next test."""
    monkeypatch.chdir(tmp_path)
    program, args, env = typed(monkeypatch, name, role, "chunk", "3")
    mode = next(m for m in TYPED if MODES[m]["role"] == role)
    c, adapter = MODES[mode], providers.adapter(name)
    assert program == providers.PROVIDERS[name]["program"] == args[0] and providers.model(c["level"], name) in args and env["IRS_ROLE"] == role
    text = " ".join(args) + "".join(Path(a).read_text() for a in args if a.endswith(".md") and Path(a).is_file())
    if c["rules"] == "skill" and getattr(adapter, "LOADS_SKILLS", False):
        assert adapter.SKILL_PROMPT.format(role=role) + " chunk 3" in args  # the program has the text of the skill
    elif c["rules"] == "skill":
        body = (ROOT / "skills" / role / "SKILL.md").read_text().split("\n---\n", 1)[-1]
        assert f"Start {role}. chunk 3" in args and (body[:200] in text or json.dumps(body)[1:200] in text)
    else:
        assert f"Start {role}. chunk 3" in args and (rules_text(mode)[:200] in text or json.dumps(rules_text(mode))[1:200] in text)


@pytest.mark.parametrize("role", ["grill", "retro"])
def test_a_program_with_no_plugin_learns_what_the_owner_types(monkeypatch, tmp_path, name, role):
    """The texts name `/irs:<skill>`. Only a program that loads the plugin has such a command. Measured with Codex: its last reply said "run `/irs:architecture`"."""
    monkeypatch.chdir(tmp_path)
    program, args, env = typed(monkeypatch, name, role)
    text = " ".join(args) + "".join(Path(a).read_text() for a in args if a.endswith(".md") and Path(a).is_file())
    loads = getattr(providers.adapter(name), "LOADS_SKILLS", False)
    assert ("is `irs <name> <args>` there" in text) != loads


def test_each_skill_that_the_owner_types_has_a_contract():
    """A skill with no contract starts only in a program that loads the plugin. `shipit` is a Python program, and it starts the agents itself."""
    roles_with_a_start = {MODES[m]["role"] for m in TYPED} | {"shipit"}
    assert set(SKILLS) <= roles_with_a_start, set(SKILLS) - roles_with_a_start


def test_each_provider_has_the_same_adapter_functions():
    for name in NAMES:
        adapter = providers.adapter(name)
        assert adapter.NAME == name and all(callable(getattr(adapter, f)) for f in ("env", "headless", "typed", "transcript", "signed_in", "usage")), name
        assert set(providers.PROVIDERS[name]["models"]) == {"strong", "standard"}
        assert session_env("reviewer-round1", name)["IRS_NO_EDIT"] == "1" and "IRS_NO_EDIT" not in session_env("implementer-build", name)


def test_a_work_chat_build_saves_a_report_with_no_security_text(tmp_path, name):
    from test_security_review import FIX as SECURITY_FIX, SECURITY
    from test_work_report import Reports

    fix = {**SECURITY_FIX, "answer": {**SECURITY_FIX["answer"], "notes": ["src/a.py: SECRETPICK (security pick)"]}}
    c = Reports(tmp_path, {"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": fix, "review-2": CLEAN}, provider=name)
    assert c.work()["state"] == "pr", c.out
    text = c.report()
    assert f"sessions of {providers.name(name)}, each" in text and "security finding (text not in the report), class: CWE-770 |" in text
    assert "SECRETPICK" not in text and SECURITY["answer"]["findings"][0]["title"] not in text


@pytest.mark.parametrize("task", ["merge main", "a later change"])
def test_the_security_review_does_not_read_again_the_code_that_a_merge_of_main_brought(tmp_path, name, task):
    """A build that merges main, because the task says so or because the builder did it. The PR had its reviews, and the code of main had them in its own PR."""
    from test_work import TASK, Chat

    c = Chat(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider=name)
    assert c.work()["state"] == "pr", c.out
    c.git("checkout", "-q", "--detach", "origin/main")
    (c.app / "main_code.py").write_text("main\n")
    c.git("add", "-A")
    c.git("commit", "-q", "-m", "main")
    c.git("push", "-q", "origin", "HEAD:main")
    c.git("checkout", "-q", "work-x-1")
    merge = "git merge -q --no-edit origin/main"
    c.cfg({"impl-1": {"script": merge, "files": {"src/c.py": "c\n"}}, "review-1": CLEAN})
    assert c.work(TASK.replace("purpose:", "merge main: yes\npurpose:") if task == "merge main" else TASK)["state"] == "pr", c.out
    read = c.security_calls()[-1]["prompt"]
    assert len(c.security_calls()) == 2 and "+++ b/src/c.py" in read and "main_code.py" not in read and "+++ b/src/a.py" not in read
    assert ("- src/a.py" in c.calls()[-1]["prompt"]) == (task == "merge main")  # the reviewer of a merge of main still reads the whole PR
    assert "- Security review: done, and no finding is open. It read what this build changed, not the code that the merge of main brought" in c.pr()["body"]
    c.git("checkout", "-q", "--detach", "origin/main")
    (c.app / "main_code.py").write_text("main 2\n")
    c.git("commit", "-q", "-am", "main 2")
    c.git("push", "-q", "origin", "HEAD:main")
    c.git("checkout", "-q", "work-x-1")
    c.cfg({"impl-1": {"script": merge}, "review-1": CLEAN})  # only the merge: the security review has nothing to read
    assert c.work(TASK.replace("purpose:", "merge main: yes\npurpose:"))["state"] == "pr", c.out
    assert len(c.security_calls()) == 2 and "- Security review: not needed, because besides the merge of main, only documents" in c.pr()["body"]


def test_a_failed_work_chat_build_saves_a_report(tmp_path, name):
    from test_work_report import Reports

    c = Reports(tmp_path, {"impl-1": {"fail": True}}, provider=name)
    assert c.work()["state"] == "failed", c.out
    assert "| result | failed (impl-1 gave no result: " in c.report() and len(c.saves()) == 1


@pytest.mark.parametrize("case", [
    "test_a_build_on_an_open_pr_opens_its_own_pr_after_the_merge",
    "test_the_same_lines_as_the_first_pr_are_no_conflict",
    "test_a_first_pr_that_changed_before_its_merge_gives_a_new_review",
    "test_a_first_pr_that_changed_in_the_same_lines_gives_a_new_plan_and_keeps_the_work",
])
def test_build_on_open_pr(tmp_path, name, case):
    import test_build

    getattr(test_build, case)(lambda cfg: world(tmp_path, name, cfg))


def test_only_a_usage_limit_leaves_a_stopped_build_to_the_app(tmp_path, name):
    """The app starts such an item again: its worktree and report are not work for the owner. An open question or a missing clone still is."""
    folder = tmp_path / "app"
    run, wt = folder / ".git" / "shipit" / "T-1", tmp_path / "app-worktrees" / "T-1"
    for new in (run, wt):
        new.mkdir(parents=True)
    (run / "report.md").write_text("stopped")
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    builds = ahead.Builds(folder, None)
    assert usage_stop.again("impl-1 gave no result: " + usage_stop.text({providers.name(name): 4_000_000_000})) > 0
    assert builds.needs_owner("T-1", None) and not builds.needs_owner("T-1", None, limited=True) and builds.needs_owner("T-1", "gone", limited=True)
    (wt / "IMPLEMENTME.md").write_text("## Questions\n- Which files?\n")
    assert builds.needs_owner("T-1", None, limited=True)
