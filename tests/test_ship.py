"""Free tests for the launcher skills/shipit/ship.py and what it prints, with a fake `claude` and `gh`. Run: uv run --with pytest pytest tests/test_ship.py"""
import json
import re
import signal
import subprocess
import sys
import time

import pytest

from build_world import CLEAN, CODE, IMPLEMENTME, SHIPIT, World

sys.path.insert(0, str(SHIPIT))
import chunk_report  # noqa: E402
import run_record  # noqa: E402
import run_report  # noqa: E402
import settings  # noqa: E402
import wave  # noqa: E402
import wave_report  # noqa: E402
from shell import Stop  # noqa: E402


def ship(w, *args):
    p = subprocess.run([sys.executable, str(SHIPIT / "ship.py"), *args], cwd=w.app, env=w.env, capture_output=True, text=True, timeout=60)
    assert not p.stderr, p.stderr
    return p


# ---------------------------------------------------------------- settings


def test_settings_are_written_and_read_back(tmp_path):
    (tmp_path / "irs-review").touch()  # the old name of approve-plans
    assert settings.read(tmp_path) == {"approve-plans": "on", "auto-merge": "on", "learn": "off", "edge-cases": "key", "flow": "key"}
    pr, new = settings.parse("#12 approve-plans off auto-merge off learn on edge-cases core flow all".split())
    settings.write(tmp_path, new)
    assert pr == "12" and settings.read(tmp_path) == new and not (tmp_path / "irs-review").exists() and (tmp_path / "irs-owner-merges").exists()
    settings.write(tmp_path, {"auto-merge": "on"})
    assert not (tmp_path / "irs-owner-merges").exists()


@pytest.mark.parametrize("words", ["learn", "learn maybe", "edge-cases on", "auto-merge of", "T-3", "12 13"])
def test_a_word_that_shipit_does_not_know_stops_it(words):
    with pytest.raises(Stop, match="usage"):
        settings.parse(words.split())


# ---------------------------------------------------------------- what ship.py starts


@pytest.fixture
def one(tmp_path):
    """A repo on main, with one ready item."""
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    (tmp_path / "plan-of-the-item.md").write_text(IMPLEMENTME)
    (w.app / "IMPLEMENTME.md").unlink()
    w.git("checkout", "-q", "main")
    w.git("branch", "-q", "-D", "t-1-x")
    return w


def test_a_wave_plans_builds_and_reports_with_no_other_claude_session(one):
    """The real ship.py, wave.py and build.py together."""
    p = ship(one)
    assert p.returncode == 0 and one.labels() == ["impl-1", "review-1"], p.stdout
    assert one.pr()["title"] == "T-1: Add x" and "Closes #7" in one.pr()["body"]
    end = p.stdout.split("The run ended")[1]
    assert "0 done, 2 for you, 0 waiting. Cost: $2.75" in end and "\n     https://github.com/me/app/pull/20\n" in end and "1. Add x\n" in end
    assert "     gh pr merge 20 --squash\n" in end and "AFTER THAT\n  " in end and "cd " not in end and "nothing to answer now" in p.stdout and "\033" not in p.stdout
    assert p.stdout.count("The run ended") == 1
    assert "Add x" in (one.app / ".git" / "shipit" / "wave-result.txt").read_text()
    saved = json.loads((one.app / ".git" / "shipit" / "wave-result.json").read_text())  # the app home/ reads it
    assert saved["titles"]["T-1"] == "Add x" and "T-1" in {s["item"] for s in saved["items"]} and " home" in p.stdout.split("TALK ABOUT IT")[1]
    assert one.git("rev-parse", "HEAD") == one.start and not one.git("status", "--porcelain")  # the main folder did not change


def test_a_build_that_failed_in_a_wave_continues_in_the_next_run(one):
    one.gh(fail=[["pr", "create"]])
    assert "T-1: failed: " in ship(one).stdout and not one.pr()
    one.gh(fail=[])
    out = ship(one).stdout
    assert one.pr() and "T-1: PR: " in out and one.labels() == ["impl-1", "review-1"], out  # no agent ran a second time


def test_a_stopped_build_waits_for_the_owner_when_the_line_of_the_item_changed(one):
    one.gh(fail=[["pr", "create"]])
    ship(one)
    plan = one.app / "plan.md"
    plan.write_text(plan.read_text().replace("Add x |", "Add x in red |"))
    one.git("commit", "-q", "-am", "plan")
    one.git("push", "-q")
    one.gh(fail=[])
    out = ship(one).stdout
    assert "T-1: not clean: " in out and "main changed its plan" in out and not one.pr() and (one.tmp / "app-worktrees" / "T-1" / "src" / "a.py").exists()


def test_the_terminal_shows_the_agent_that_runs(one):
    one.cfg({"impl-1": {**CODE, "sleep": 1.5}, "review-1": CLEAN})
    code = f"import sys; sys.path.insert(0, {str(SHIPIT)!r}); import ship, wave; wave.POLL = 0.2; ship.main()"
    out = subprocess.run([sys.executable, "-c", code], cwd=one.app, env=one.env, capture_output=True, text=True, timeout=60).stdout
    assert out.count("T-1: runs: impl-1") == 1


def test_an_implementme_file_starts_the_build_of_that_item(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    out = ship(w).stdout
    assert w.pr() and "settings: " not in out and "T-1: clean after round 1" in out


def test_a_build_with_no_implementme_file_any_more_continues(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    w.gh(fail=[["pr", "create"]])
    ship(w)
    assert not w.pr() and not (w.app / "IMPLEMENTME.md").exists()
    w.gh(fail=[])
    ship(w)
    assert w.pr() and w.labels() == ["impl-1", "review-1"]


def test_a_pr_number_starts_comment_mode(tmp_path):
    w = World(tmp_path, {})
    w.gh(prs=[{"number": 20, "url": "u", "headRefName": "t-1-x", "title": "T-1: Add x", "body": "", "state": "MERGED"}])
    assert "PR #20 is not an open PR" in ship(w, "#20").stdout


@pytest.mark.parametrize("args", [["edge-cases", "core"], ["edge-cases core flow all"], ["auto-merge", "off"], ["auto-merge", "on"], ["approve-plans", "on"], ["learn", "on"]])
def test_only_a_setting_builds_nothing(one, args):
    p = ship(one, *args)
    assert p.returncode == 0 and " ".join(args[:2])[:15] in p.stdout and "Nothing starts" in p.stdout and not one.calls() and "shipit builds" not in p.stdout


def test_a_plan_that_is_not_in_the_fixed_form_gives_warnings_and_builds(one):
    assert "warning, its plan is not in the fixed form: no section `## Approach`" in ship(one).stdout and one.pr()
    report = (one.app / ".git" / "shipit" / "T-1" / "report.md").read_text()
    assert "IMPLEMENTME.md is not in the fixed form: no section `## Approach`" in report.split("## Deviations")[1]


# ---------------------------------------------------------------- Ctrl+C in a wave


def until(test, seconds=20):
    end = time.time() + seconds
    while not test():
        assert time.time() < end
        time.sleep(0.05)


def start(w):
    return subprocess.Popen([sys.executable, str(SHIPIT / "ship.py")], cwd=w.app, env=w.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_ctrl_c_one_time_ends_the_wave_after_the_agent_that_runs(one):
    one.cfg({"impl-1": {**CODE, "sleep": 2}, "review-1": CLEAN})
    p = start(one)
    until((one.tmp / "at-impl-1").exists)
    p.send_signal(signal.SIGINT)
    out, err = p.communicate(timeout=30)
    assert not err and "Press Ctrl+C again" in out and "It stopped before its end." in out and "Add x" in out and one.labels() == ["impl-1"], out + err
    assert "/pull/20" in ship(one).stdout and one.labels() == ["impl-1", "review-1"]


@pytest.mark.parametrize("signals", [[signal.SIGINT, signal.SIGINT, signal.SIGINT], [signal.SIGTERM], [signal.SIGHUP]])
def test_a_second_ctrl_c_or_a_closed_window_stops_the_agent_and_the_next_run_continues(one, signals):
    one.cfg({"impl-1": {**CODE, "sleep": 60}, "review-1": CLEAN})
    p = start(one)
    until((one.tmp / "at-impl-1").exists)
    for s in signals:
        p.send_signal(s)
        time.sleep(0.3)
    out, err = p.communicate(timeout=30)
    assert not err and "It stopped before its end." in out and "Add x" in out, out + err
    one.cfg({"impl-1": CODE, "review-1": CLEAN})
    out = ship(one).stdout
    assert "/pull/20" in out and one.labels() == ["impl-1", "impl-1", "review-1"], out
    assert "old/t-1-x-impl-1" in one.git("branch", "--list", "old/*")  # the half-done work is kept


def test_a_plan_that_was_stopped_in_the_middle_is_removed_so_nothing_builds_it(one):
    claude = one.tmp / "bin" / "claude"
    real = claude.read_text()
    claude.write_text(real.replace('    print(json.dumps({"result": "ok", "total_cost_usd": 0.5}))', '    (tmp / "at-plan").touch()\n    time.sleep(60)'))
    p = start(one)
    until((one.tmp / "at-plan").exists)
    p.send_signal(signal.SIGTERM)
    out, err = p.communicate(timeout=30)
    assert not err and "Add x\n     It stopped before its end. Look at the reason below. The next run\n     continues.\n     you stopped it\n" in out and not (one.tmp / "app-worktrees" / "T-1").exists()
    claude.write_text(real)
    assert "/pull/20" in ship(one).stdout


# ---------------------------------------------------------------- the end of a wave


def test_each_state_has_its_next_step():
    source = "".join((SHIPIT / f"{name}.py").read_text() for name in ("wave", "plan_pr", "item_prs"))
    states = set(re.findall(r'"state": "([^"]+)"', source)) | set(re.findall(r'(?:verdict = |return )\("([^"]+)", ', source)) | set(wave.CHECKS.values())
    states |= {run_record.NOT_CLEAN, run_record.ANDON, run_record.FAILING, run_record.FAILED, run_record.PAUSED, run_record.STOPPED, "PR, CI not done", "PR, CI failed", "merged in homelab"}
    assert len(states) > 25 and not [s for s in states if s != "OPEN" and wave_report.next_step(s) is None]


def test_a_pr_with_a_conflict_tells_the_owner_to_merge_main_first():
    r = {"folder": "app", "item": "T-1", "state": run_report.PR, "pr": "7", "checks": "checks: not started: the PR has a conflict with main"}
    assert run_report.next_step(r).startswith("Merge main into the branch of PR #7")


def test_the_reasons_for_a_review_are_short_lines_with_no_repeat():
    critical = ["agent permissions (a.md)", "a paid call (b.py)"]
    why = [*critical, f"the reviewer asks for you: {'; '.join(critical)}", *(f"not fully proven: Done when {n}: Given a job type, when the wo" for n in (1, 2, 10))]
    gaps = [["Done when 1: x", "ran", ""], ["Done when 2: x", "needs a token", ""], ["Done when 10: x", "needs a token", ""]]
    assert wave_report.to_check(why, gaps) == "agent permissions; a paid call; 3 results with no full proof"
    assert wave_report.to_check(["large: 309 changed code lines", "the reviewer asks for you: It moves money; look. And more."]) == "It moves money; look; large: 309 changed code lines"


def test_each_pr_has_its_link_one_line_to_check_and_its_merge_command():
    url = "https://github.com/me/app/pull/20"
    items = [{"item": "T-1", "state": "PR open", "detail": f"{url} | you review it: x", "why": ["x"], "test": "zsh t.sh"}, {"item": "T-2", "state": "held", "detail": "edits the same files as T-1"},
             {"item": "T-3", "state": "PR", "detail": "https://github.com/me/other/pull/7"}]
    out = {"items": items, "titles": {"T-1": "Add x"}, "repo": "me/app"}
    text = wave_report.render(out, "shipit", width=56)
    lines = [x.strip() for x in text.splitlines()]
    assert {url, "Check: x", "zsh t.sh", "gh pr merge 20 --squash", "gh pr merge 7 --squash --repo me/other", "shipit <PR number>"} <= set(lines)
    assert "A PR of other: run it in the folder of that repo." in " ".join(lines)
    assert "--repo me/app" in wave_report.render(out, "cd /app && shipit", width=60)


@pytest.mark.parametrize("state", ["PR open", "PR, CI failed", "PR, conflict"])
def test_the_end_of_a_run_never_tells_the_owner_to_merge_a_held_pr(state):
    url = "https://github.com/me/app/pull/7"
    items = [{"item": "T-1", "state": state, "detail": f"{url} | on hold: old length", "why": ["x"], "test": "zsh t.sh"}]
    text = wave_report.render({"items": items, "repo": "me/app"}, "shipit", width=90)
    assert "On hold: old length" in text and "Do not merge it" in text and url in text
    assert "gh pr merge" not in text and "zsh t.sh" not in text and "Merge it" not in text


def test_the_test_script_runs_in_a_copy_and_deletes_it(one):
    one.git("checkout", "-q", "-b", "pr")
    (one.app / "only-in-pr").touch()
    one.git("add", "-A")
    one.git("commit", "-q", "-m", "x")
    one.git("push", "-q", "origin", "HEAD:refs/pull/20/head")
    one.git("checkout", "-q", "main")
    go = lambda *commands: subprocess.run(["zsh", "-c", wave_report.test_script("https://github.com/me/app/pull/20", [["a", "b", c] for c in commands], str(one.app))], capture_output=True, text=True)  # noqa: E731
    good, bad = go("ls only-in-pr", "ls only-in-pr"), go("ls no-file", "echo 'second ran'")
    assert good.returncode == 0 and good.stdout.count("> ls only-in-pr") == 1 and "All tests passed" in good.stdout, good
    assert bad.returncode == 1 and "\nsecond ran\n" in bad.stdout and "A test failed" in bad.stdout
    assert len(one.git("worktree", "list").splitlines()) == 1 and one.git("branch", "--show-current") == "main"


def test_an_owner_task_shows_each_step_and_a_missing_guide_shows_the_plan():
    guide = {"why": "A server.", "time": "1 hour", "cost": "5 USD", "not_checked": ["the price"], "steps": [{"do": "Make a key.", "link": "https://x.y/z", "commands": ["cd /a && ssh-keygen -t ed25519 -f " + "k" * 60, "ls \\\n  -l"], "see": "Two files."}]}
    task = {"item": "T-1", "state": "owner task", "detail": "d", "guide": guide, "file": "owner-T-1.txt"}
    items = [task, {"item": "T-2", "state": "owner task", "detail": "d", "line": "- [ ] T-2: Pay (owner task): do it | done: paid (after: none)"}]
    first, second = wave_report.render({"items": items, "repo": "me/app"}, "again", width=60).split("  2. T-2\n")
    assert "1 hour. Its 2 steps" in first and "     less owner-T-1.txt\n" in first and "Make a key" not in first
    assert "could not write its steps" in second and "plan.md (T-2)" in second
    text = wave_report.guide_text(task, "Server", "me/app")
    assert "1. Make a key.\n" in text and "  cd /a && ssh-keygen -t ed25519 -f " + "k" * 60 + "\n" in text and "\n   ls \\\n     -l\n" in text and "You see: Two files." in text and "- the price" in text
    assert "2. Check the task in plan.md." in text and "https://github.com/me/app/edit/main/plan.md\n" in text


# ---------------------------------------------------------------- the steps of an owner task


PAY = "\n- [ ] T-3: Pay (owner task): do it, D-4 | done: paid (after: none)\n"
GUIDE = {"why": "w", "time": "t", "cost": "none", "steps": [{"do": "Open the page.", "link": "https://x.y", "commands": [], "see": "ok"}], "not_checked": []}


@pytest.fixture
def pay(one, monkeypatch):
    """A repo whose plan has an owner task, and the calls of the agent."""
    import owner_guides
    (one.app / "plan.md").write_text((one.app / "plan.md").read_text() + PAY)
    (one.app / "docs").mkdir(exist_ok=True)
    (one.app / "docs" / "decisions.md").write_text("| Pay | D-4 | by card |\n| Other | D-40 | no |\n")
    one.git("add", "-A")
    one.git("commit", "-q", "-m", "plan")
    one.git("push", "-q")
    (one.app / ".git" / "shipit").mkdir(exist_ok=True)
    calls, reply = [], {"text": json.dumps(GUIDE), "ok": True}

    def agent(folder, mode, text, file):
        calls.append(text)
        assert folder.exists() and folder != one.app
        file.write_text(json.dumps({"result": reply["text"]}))
        return reply["ok"], "said", {"usd": 0.5}

    monkeypatch.setattr(owner_guides, "headless", agent)

    def go():
        out, said = {"items": [{"item": "T-3", "state": "owner task", "detail": "d"}]}, []
        owner_guides.add(one.app, one.app / ".git", out, lambda tid, state, detail: said.append(detail))
        assert not (one.tmp / "app-worktrees" / "owner-guide").exists()
        return out["items"][0], said
    return go, calls, reply


def test_the_steps_are_written_one_time_and_again_when_a_decision_changes(pay, one):
    go, calls, _ = pay
    s, _ = go()
    assert s["guide"]["steps"][0]["link"] == "https://x.y" and s["sessions"]["guide"]["usd"] == 0.5 and "by card" in calls[0] and "D-40" not in calls[0]
    again, said = go()
    assert again["guide"] == s["guide"] and len(calls) == 1 and not said and "sessions" not in again
    (one.app / "docs" / "decisions.md").write_text("| Pay | D-4 | by bank |\n")
    one.git("commit", "-q", "-am", "d")
    one.git("push", "-q")
    go()
    assert len(calls) == 2


@pytest.mark.parametrize("bad", [{"text": "no JSON"}, {"text": '{"steps": []}'}, {"text": '{"steps": ["x"]}'}, {"ok": False}])
def test_a_guide_that_failed_is_not_kept_and_the_task_keeps_its_text(pay, bad):
    go, calls, reply = pay
    reply.update(bad)
    s, said = go()
    assert "guide" not in s and "- [ ] T-3: Pay" in s["line"] and "No steps" in said[-1]
    go()
    assert len(calls) == 2  # the next run tries again


def test_no_agent_starts_after_a_stop(pay, one):
    go, calls, _ = pay
    (one.app / ".git" / "shipit" / "wave-stop").touch()
    assert "guide" not in go()[0] and not calls


def test_the_end_of_a_wave_wraps_text_and_keeps_a_command_in_one_line():
    command = "git worktree remove --force /Users/me/Projects/app-worktrees/T-1"
    items = [{"item": "T-1", "state": "not clean", "detail": f"{'word ' * 30}. To build it from zero: {command}, then /irs:shipit"},
             {"item": "T-2", "state": "held", "detail": "edits the same files as T-1"},
             {"item": "T-3", "state": "PR", "detail": "u3 | you review it: a; b", "why": ["a", "b"]}]
    out = {"items": items, "titles": {"T-1": "Add x"}}
    text = wave_report.render(out, "again", width=60)
    assert command in text and all(len(line) <= 60 for line in text.splitlines() if command not in line)
    assert text.index("STARTS AFTER") < text.index("T-2") < text.index("YOUR TURN") < text.index("1. T-3") < text.index("2. Add x")
    assert "\033[" not in text and re.sub(r"\033\[[\d;]+m", "", wave_report.render(out, "again", width=60, color=True)) == text


def test_the_end_of_a_wave_has_the_cost_and_one_next_step_for_items_with_the_same_state():
    items = [{"item": "T-1", "state": "PR", "detail": "u1", "sessions": {"implementme": {"usd": 1.25}, "shipit": {"usd": 2}}},
             {"item": "T-2", "state": "PR", "detail": "u2"}, {"item": "T-3", "state": "merged", "detail": "merged by shipit"}]
    text = wave_report.render({"items": items}, "cd x && y", ["/r/chunk.md"])
    assert "$3.25" in text and "2 for you" in text and "✓ T-3" in text and "✓ chunk report: /r/chunk.md" in text
    assert "No item can start" in wave_report.render({"items": []}, "x")


# ---------------------------------------------------------------- the chunk report


def test_a_finished_chunk_gets_its_report_one_time(one):
    plan = one.app / "plan.md"
    plan.write_text("### Chunk 1: A | status: done\n- [x] T-1: Add x | done: it works (after: none)\n\n- [x] T-2: Pay (owner task): do it | done: paid\n\n- [x] T-3: Old | done: it works\n")
    (one.app / "docs" / "adr").mkdir(parents=True)
    for k, chunk in enumerate(("1", "1 (line item T-1)", "12"), 1):
        (one.app / "docs" / "adr" / f"000{k}-x.md").write_text(f"# 000{k}: x\n\n- chunk: {chunk}\n- plan.md: D-{k}\n")
    one.git("add", ".")
    one.git("commit", "-q", "-m", "done")
    one.git("push", "-q")
    record = one.app / ".git" / "shipit" / "T-1"
    record.mkdir(parents=True)
    (record / "result.json").write_text(json.dumps({"state": "pr", "pr": "20", "usd": 3}))
    (record / "wave-implementme.json").write_text('{"total_cost_usd": 1.5}')
    (record / "report.md").write_text("# x\n\n## Outcome\n- Review rounds: 2.\n\n## Change size\n| part | files | lines added | lines removed |\n|---|---|---|---|\n| src | 1 | 1,000 | 5 |\n| tests | 1 | 20 | 0 |\n| other (docs) | 1 | 9 | 9 |\n\n"
                                      "## Review findings\n| id | round | type |\n|---|---|---|\n| F-1 | 1 | bug |\n| F-2 | 1 | docs |\n\n## Cost\n| agent | usd |\n|---|---|\n| impl-1 | 1 |\n\n| total | | 9 | 1 | 1 | 1 | 1 | 5,000 | 12.5 |\n\n## Time\n- x\n")
    out = ship(one).stdout
    text = (one.app / ".git" / "shipit" / "chunk-1.md").read_text()
    assert "✓ chunk report:" in out and "| T-1 | #20 | 1,025 | 2 | 2 | 5,000 | 12.5 | 4.5 |" in text, text
    assert "| T-3 | not recorded |" in text and "| items | 2; owner tasks: 1 |" in text and "| decisions | 2 |" in text and "Largest item: T-1, 1,025 lines. Under 400: no." in text
    heads = lambda t: [x for x in t.splitlines() if x.startswith("## ")]  # noqa: E731
    template = (SHIPIT / "chunk-report-template.md").read_text()
    assert heads(text) == heads(template)
    assert next(x for x in text.splitlines() if x.startswith("| item |")) == next(x for x in template.splitlines() if x.startswith("| item |"))
    assert "chunk report" not in ship(one).stdout


def test_an_error_in_a_chunk_report_does_not_hide_the_result(one, monkeypatch, capsys):
    import ship as launcher
    monkeypatch.setattr(launcher, "run_wave", lambda show, started: {"items": [], "titles": {}, "chunk_reports_needed": [1], "repo": "me/app"})
    monkeypatch.setattr(chunk_report, "write", lambda *a: 1 / 0)
    (one.app / ".git" / "shipit").mkdir()
    launcher.wave(one.app, one.app / ".git")
    out = capsys.readouterr().out
    assert "chunk 1: not written: ZeroDivisionError" in out and "The run ended" in out
