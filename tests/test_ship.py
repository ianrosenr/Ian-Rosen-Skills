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
    assert "T-1: PR: https://github.com/me/app/pull/20 | you review it: " in p.stdout and "cost of this run: $2.75" in p.stdout
    assert "- T-1: Review and merge it." in p.stdout and "Run shipit again: cd " in p.stdout and "nothing to answer now" in p.stdout
    assert p.stdout.count("The run ended") == 1
    assert "T-1: PR" in (one.app / ".git" / "shipit" / "wave-result.txt").read_text()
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
    assert w.pr() and "settings: " in out and "T-1: clean after round 1" in out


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
    assert not err and "Press Ctrl+C again" in out and "T-1: paused" in out and one.labels() == ["impl-1"], out + err
    assert "T-1: PR" in ship(one).stdout and one.labels() == ["impl-1", "review-1"]


@pytest.mark.parametrize("signals", [[signal.SIGINT, signal.SIGINT, signal.SIGINT], [signal.SIGTERM], [signal.SIGHUP]])
def test_a_second_ctrl_c_or_a_closed_window_stops_the_agent_and_the_next_run_continues(one, signals):
    one.cfg({"impl-1": {**CODE, "sleep": 60}, "review-1": CLEAN})
    p = start(one)
    until((one.tmp / "at-impl-1").exists)
    for s in signals:
        p.send_signal(s)
        time.sleep(0.3)
    out, err = p.communicate(timeout=30)
    assert not err and "T-1: paused" in out, out + err
    one.cfg({"impl-1": CODE, "review-1": CLEAN})
    out = ship(one).stdout
    assert "T-1: PR" in out and one.labels() == ["impl-1", "impl-1", "review-1"], out
    assert "old/t-1-x-impl-1" in one.git("branch", "--list", "old/*")  # the half-done work is kept


def test_a_plan_that_was_stopped_in_the_middle_is_removed_so_nothing_builds_it(one):
    claude = one.tmp / "bin" / "claude"
    real = claude.read_text()
    claude.write_text(real.replace('    print(json.dumps({"result": "ok", "total_cost_usd": 0.5}))', '    (tmp / "at-plan").touch()\n    time.sleep(60)'))
    p = start(one)
    until((one.tmp / "at-plan").exists)
    p.send_signal(signal.SIGTERM)
    out, err = p.communicate(timeout=30)
    assert not err and "T-1: paused: you stopped it" in out and not (one.tmp / "app-worktrees" / "T-1").exists()
    claude.write_text(real)
    assert "T-1: PR" in ship(one).stdout


# ---------------------------------------------------------------- the end of a wave


def test_each_state_has_its_next_step():
    source = "".join((SHIPIT / f"{name}.py").read_text() for name in ("wave", "plan_pr", "item_prs"))
    states = set(re.findall(r'"state": "([^"]+)"', source)) | set(re.findall(r'(?:verdict = |return )\("([^"]+)", ', source)) | set(wave.CHECKS.values())
    states |= {run_record.NOT_CLEAN, run_record.ANDON, run_record.FAILING, run_record.FAILED, run_record.PAUSED, run_record.STOPPED, "PR, CI not done", "PR, CI failed", "merged in homelab"}
    assert len(states) > 25 and not [s for s in states if s != "OPEN" and wave_report.next_step(s) is None]


def test_the_end_of_a_wave_has_the_cost_and_one_next_step_for_items_with_the_same_state():
    items = [{"item": "T-1", "state": "PR", "detail": "u1", "sessions": {"implementme": {"usd": 1.25}, "shipit": {"usd": 2}}},
             {"item": "T-2", "state": "PR", "detail": "u2"}, {"item": "T-3", "state": "merged", "detail": "merged by shipit"}]
    text = wave_report.render({"items": items}, "cd x && y", ["/r/chunk.md"])
    assert "$3.25" in text and "- T-1, T-2: Review and merge it." in text and "- T-3" not in text and "chunk report: /r/chunk.md" in text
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
    assert "chunk report: " in out and "| T-1 | #20 | 1,025 | 2 | 2 | 5,000 | 12.5 | 4.5 |" in text, text
    assert "| T-3 | not recorded |" in text and "| items | 2; owner tasks: 1 |" in text and "| decisions | 2 |" in text and "Largest item: T-1, 1,025 lines. Under 400: no." in text
    heads = lambda t: [x for x in t.splitlines() if x.startswith("## ")]  # noqa: E731
    template = (SHIPIT / "chunk-report-template.md").read_text()
    assert heads(text) == heads(template)
    assert next(x for x in text.splitlines() if x.startswith("| item |")) == next(x for x in template.splitlines() if x.startswith("| item |"))
    assert "chunk report" not in ship(one).stdout


def test_an_error_in_a_chunk_report_does_not_hide_the_result(one, monkeypatch, capsys):
    import ship as launcher
    monkeypatch.setattr(launcher, "run_wave", lambda show, started: {"items": [], "chunk_reports_needed": [1], "repo": "me/app"})
    monkeypatch.setattr(chunk_report, "write", lambda *a: 1 / 0)
    (one.app / ".git" / "shipit").mkdir()
    launcher.wave(one.app, one.app / ".git")
    out = capsys.readouterr().out
    assert "chunk 1: not written: ZeroDivisionError" in out and "The run ended" in out
