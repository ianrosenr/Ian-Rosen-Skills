"""Free tests: `auto` chooses the provider of each session from the usage of each plan, and a session that stops at a usage limit runs again on another provider.

No test reads the real usage: a test gives its own numbers (World(usage=...) writes the usage file of a temporary home, and conftest.py replaces the reader in the test process).

Run: uv run --with pytest pytest tests/test_auto_provider.py
"""
import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import provider_claude  # noqa: E402
import provider_codex  # noqa: E402
import providers  # noqa: E402
import roles  # noqa: E402
import settings  # noqa: E402
import usage_limits  # noqa: E402
import usage_stop  # noqa: E402
from build_world import CLEAN, CODE, World  # noqa: E402
from contracts import MODES  # noqa: E402

FIRST, SECOND = list(providers.PROVIDERS)[:2]
LATER = time.time() + 7200


@pytest.fixture
def usage(monkeypatch, tmp_path):
    """Give the usage of each provider: usage({provider: percent, or a list of limits, or None for a read that failed, or False for not signed in})."""
    monkeypatch.setattr(usage_limits, "FILE", tmp_path / "config" / "usage.json")  # also for a test file outside this folder, which gets no conftest.py
    monkeypatch.setattr(providers, "CHOICE", tmp_path / "config" / "provider")
    asked = []

    def give(numbers):
        def ask(provider):
            asked.append(provider)
            n = numbers.get(provider, 10)
            return n is not False, n if isinstance(n, list) or n is None else None if n is False else [{"name": "Limit", "percent": n, "resets": LATER}]
        monkeypatch.setattr(usage_limits, "ask", ask)
        monkeypatch.delenv("IRS_PROVIDER", raising=False)
        usage_limits.FILE.unlink(missing_ok=True)
        return asked
    return give


# ---------------------------------------------------------------- the choice


def test_auto_is_the_default_and_takes_the_first_provider_below_the_threshold(usage):
    usage({FIRST: 89, SECOND: 5})
    assert providers.choice() == "auto" and providers.pick("standard") == (FIRST, "") and providers.current() == FIRST


def test_at_the_threshold_the_next_provider_runs_and_the_reason_is_given(usage):
    usage({FIRST: 90, SECOND: 5})
    assert providers.pick("standard") == (SECOND, f"{providers.name(FIRST)} is at 90 % of its usage limit")
    assert providers.resolve("reviewer-round1") == (SECOND, providers.model("strong", SECOND), f"{providers.name(FIRST)} is at 90 % of its usage limit")


def test_when_each_provider_is_above_the_threshold_the_lowest_one_runs(usage):
    usage({FIRST: 97, SECOND: 93})
    assert providers.pick("standard")[0] == SECOND
    usage({FIRST: 93, SECOND: 97})
    assert providers.pick("standard") == (FIRST, "")


def test_a_usage_that_cannot_be_read_does_not_block_the_first_provider(usage):
    usage({FIRST: None, SECOND: 5})
    assert providers.pick("standard") == (FIRST, "")


def test_a_provider_that_is_not_signed_in_does_not_count(usage):
    usage({FIRST: False, SECOND: 95})
    assert providers.pick("standard") == (SECOND, f"{providers.name(FIRST)} is not installed or not signed in")
    usage({FIRST: False, SECOND: False})
    assert providers.pick("standard") == (FIRST, "")  # its start says what is wrong


def test_a_limit_of_another_model_does_not_count(usage, monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS[FIRST], "models", {"strong": "big-1", "standard": "small-2"})
    usage({FIRST: [{"name": "Session", "percent": 40}, {"name": "Week (Big)", "percent": 99, "model": "Big"}], SECOND: 5})
    assert providers.pick("standard")[0] == FIRST and providers.pick("strong")[0] == SECOND  # the limit of the model `big` counts only for a session that uses it
    assert usage_limits.percent(FIRST, "small-2") == 40 and usage_limits.percent(FIRST, "big-1") == 99


def test_a_named_provider_is_never_replaced(usage, monkeypatch):
    usage({FIRST: 100, SECOND: 5})
    providers.choose(FIRST)
    assert providers.pick("standard") == (FIRST, "") and providers.pick("standard", tried=[FIRST]) == (None, "")
    monkeypatch.setenv("IRS_PROVIDER", SECOND)  # one run
    assert providers.choice() == SECOND and providers.pick("standard") == (SECOND, "")
    monkeypatch.delenv("IRS_PROVIDER")
    providers.choose("auto")
    assert providers.pick("standard")[0] == SECOND and providers.CHOICE.read_text() == "auto\n"


def test_a_provider_that_was_tried_in_this_step_does_not_run_again(usage):
    usage({FIRST: 5, SECOND: 5})
    assert providers.pick("standard", tried=[FIRST]) == (SECOND, f"{providers.name(FIRST)} reached its usage limit") and providers.pick("standard", tried=[FIRST, SECOND]) == (None, "")


def test_the_settings_line_and_the_command_say_auto(usage, tmp_path):
    usage({FIRST: 95, SECOND: 5})
    assert settings.line(tmp_path).endswith(", provider auto")
    said = settings.provider("")
    assert said.startswith("provider: auto.") and f"Now: {providers.name(SECOND)}, because {providers.name(FIRST)} is at 95 % of its usage limit." in said


# ---------------------------------------------------------------- the usage file


def test_the_usage_is_read_one_time_for_some_minutes(usage, monkeypatch):
    asked = usage({FIRST: 50})
    assert [usage_limits.percent(FIRST, "m") for _ in range(3)] == [50, 50, 50] and asked == [FIRST]
    monkeypatch.setattr(usage_limits, "KEEP", 0)
    assert usage_limits.percent(FIRST, "m") == 50 and asked == [FIRST, FIRST]


def test_a_read_that_failed_is_tried_again_sooner(usage, monkeypatch):
    asked = usage({FIRST: None})
    assert usage_limits.percent(FIRST, "m") is None and usage_limits.percent(FIRST, "m") is None and asked == [FIRST]
    monkeypatch.setattr(usage_limits, "KEEP_FAILED", 0)
    usage_limits.percent(FIRST, "m")
    assert len(asked) == 2 and usage_limits.KEEP_FAILED < usage_limits.KEEP


def test_parallel_builds_read_the_usage_one_time(usage, monkeypatch):
    asked = usage({})
    slow = usage_limits.ask
    monkeypatch.setattr(usage_limits, "ask", lambda provider: time.sleep(0.2) or slow(provider))
    threads = [threading.Thread(target=usage_limits.percent, args=(FIRST, "m")) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert asked == [FIRST] and json.loads(usage_limits.FILE.read_text())[FIRST]["limits"][0]["percent"] == 10


def test_a_full_provider_counts_as_full_until_its_limit_starts_again(usage, monkeypatch):
    usage({FIRST: 5, SECOND: 5})
    assert usage_limits.mark_full(FIRST, "m", LATER) == LATER and usage_limits.full_until(FIRST) == LATER and usage_limits.percent(FIRST, "m") == 100
    assert providers.pick("standard") == (SECOND, f"{providers.name(FIRST)} reached its usage limit")
    monkeypatch.setattr(usage_limits.time, "time", lambda: LATER + 1)
    assert usage_limits.full_until(FIRST) == 0 and providers.pick("standard")[0] == FIRST


def at(monkeypatch, seconds):
    """The clock shows a time that is `seconds` from now."""
    now = time.time() + seconds
    monkeypatch.setattr(usage_limits.time, "time", lambda: now)


@pytest.mark.parametrize("provider", providers.PROVIDERS)
def test_new_numbers_end_a_wrong_mark_before_its_time(usage, monkeypatch, provider):
    usage({provider: [{"name": "Session", "percent": 55, "resets": LATER}, {"name": "Week", "percent": 70, "resets": LATER}]})
    usage_limits.mark_full(provider, "m", LATER)
    assert usage_limits.about(provider, fresh=True)["full_until"] == LATER  # the numbers can be late, so the mark counts for some minutes
    at(monkeypatch, usage_limits.KEEP + 1)
    assert usage_limits.full_until(provider) == 0 and usage_limits.percent(provider, "m") == 70


@pytest.mark.parametrize("provider", providers.PROVIDERS)
@pytest.mark.parametrize("numbers", [100, None, [], [{"name": "Session", "percent": None, "resets": LATER}], [{"name": "Session", "percent": 5}, {"name": "Week (Big)", "percent": 99, "model": "Big"}]])
def test_a_mark_stays_when_the_numbers_do_not_show_that_it_is_wrong(usage, monkeypatch, provider, numbers):
    usage({provider: numbers})
    usage_limits.mark_full(provider, "m", LATER)
    at(monkeypatch, usage_limits.KEEP + 1)
    assert usage_limits.full_until(provider) == LATER and usage_limits.percent(provider, "m") == 100


def test_a_mark_of_an_older_version_ends_too(usage):
    usage({FIRST: 55})
    usage_limits.mark_full(FIRST, "m", LATER)
    usage_limits.FILE.write_text(json.dumps({FIRST: {"at": 0, "ready": True, "limits": None, "full_until": LATER}}))
    assert usage_limits.percent(FIRST, "m") == 55


def test_the_end_of_a_full_limit_comes_from_the_usage_when_the_session_did_not_say_it(usage):
    usage({FIRST: [{"name": "Session", "percent": 100, "resets": LATER}, {"name": "Week", "percent": 30, "resets": LATER + 9}]})
    assert usage_limits.mark_full(FIRST, "m") == LATER
    usage({FIRST: None})
    assert time.time() + usage_limits.NOT_KNOWN - 5 < usage_limits.mark_full(FIRST, "m") <= time.time() + usage_limits.NOT_KNOWN


# ---------------------------------------------------------------- what each program says at its limit


@pytest.mark.parametrize("text, full", [("You've hit your session limit · resets 3pm", True), ("Claude usage limit reached. Your limit will reset at 3pm.", True), ("Claude AI usage limit reached|1798515600", True),
                                        ("You've hit your weekly limit · resets Dec 30", True), ("Invalid API key · Please run /login", False), ("API Error: 529 overloaded", False), ("Not logged in", False)])
def test_the_text_of_a_usage_limit_of_claude_is_found(text, full):
    assert bool(provider_claude.USAGE_LIMIT.search(text)) is full


@pytest.mark.parametrize("text, full", [("You've hit your usage limit. Try again at 3:15 PM.", True), ("You've hit your usage limit. Upgrade to Pro", True), ("stream error: unexpected status 401 Unauthorized", False), ("Not logged in", False)])
def test_the_text_of_a_usage_limit_of_codex_is_found(text, full):
    assert bool(provider_codex.USAGE_LIMIT.search(text)) is full


# ---------------------------------------------------------------- one item on more than one provider


def sessions_of(w):
    return [(s["label"], s["provider"], "full" in s) for s in json.loads((w.R / "state.json").read_text())["sessions"] if s["label"] != "security-1"]


def test_auto_runs_each_session_on_the_second_provider_when_the_first_is_near_its_limit(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider="auto", usage={FIRST: 95})
    r = w.build()
    assert r["result"] == "clean after round 1" and {c["program"] for c in w.all_calls()} == {SECOND}, w.out
    why = f"{providers.name(FIRST)} is at 95 % of its usage limit"
    assert f"impl-1: it ran on {providers.name(SECOND)}, because {why}" in w.out and f"impl-1 ran on {SECOND}: {why}." in (w.R / "report.md").read_text()
    assert f"sessions of {providers.name(SECOND)}, each" in (w.R / "report.md").read_text()


def test_auto_says_nothing_when_the_first_provider_runs(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN}, provider="auto")
    r = w.build()
    assert r["result"] == "clean after round 1" and {c["program"] for c in w.all_calls()} == {FIRST} and "it ran on" not in w.out and " ran on " not in (w.R / "report.md").read_text(), w.out


def test_a_session_that_stops_at_a_usage_limit_runs_again_on_the_next_provider(tmp_path):
    """The first provider stops in the middle of the build, after a commit. Its work goes to an old/ branch, and the next provider builds from the same start. Each later session is of the next provider."""
    w = World(tmp_path, {"impl-1": {**CODE, "full": [FIRST]}, "review-1": CLEAN}, provider="auto")
    r = w.build()
    assert (r["state"], r["result"]) == ("pr", "clean after round 1"), w.out
    assert [(c["label"], c["program"], c["resumed"]) for c in w.calls()] == [("impl-1", FIRST, False), ("impl-1", SECOND, False), ("review-1", SECOND, False)]
    assert sessions_of(w) == [("impl-1", FIRST, True), ("impl-1", SECOND, False), ("review-1", SECOND, False)]
    report, old = (w.R / "report.md").read_text(), w.git("branch", "--list", "old/*")
    assert "old/t-1-x-impl-1-" in old and f"impl-1: {providers.name(FIRST)} reached its usage limit, so the step ran again from its start on another provider. The half-done work is in the branch old/t-1-x-impl-1-" in report
    assert f"impl-1 stopped on {FIRST}: it reached its usage limit." in report and f"sessions of {providers.name(FIRST)} and {providers.name(SECOND)}, each" in report
    assert w.git("log", "--format=%s", f"{w.start}..t-1-x").splitlines().count("impl-1") == 1  # one build in the branch, not two
    kept = json.loads((tmp_path / ".config" / "shipit" / "usage.json").read_text())
    assert kept[FIRST]["full_until"] > time.time() and not kept[SECOND]["full_until"]


def test_when_each_provider_is_full_the_run_stops_and_says_when_the_limit_starts_again(tmp_path):
    w = World(tmp_path, {"impl-1": {**CODE, "full": [FIRST, SECOND]}}, provider="auto")
    r = w.build()
    assert r["state"] == "failed" and "reached their usage limits. The first limit starts again at 20" in r["reason"] and usage_stop.again(r["reason"]) > time.time() and "No other provider can run now" in r["reason"], w.out
    assert [c["program"] for c in w.calls()] == [FIRST, SECOND] and not w.pr()  # each provider one time, and no loop


def test_a_named_provider_that_is_full_stops_the_run_and_no_other_one_starts(tmp_path):
    w = World(tmp_path, {"impl-1": {**CODE, "full": [FIRST]}}, provider="auto")
    (tmp_path / ".config" / "shipit" / "provider").write_text(FIRST + "\n")
    r = w.build()
    assert r["state"] == "failed" and f"{providers.name(FIRST)} reached its usage limit. The limit starts again at" in r["reason"] and [c["program"] for c in w.calls()] == [FIRST], w.out


def test_one_more_request_to_a_full_provider_becomes_a_fresh_run_on_the_next_one(tmp_path):
    """The first session gives no JSON. The request for it stops at the usage limit: a session id goes only to its own program, so the step runs again from its start on the next provider."""
    w = World(tmp_path, {"impl-1": {**CODE, "answer": None, "full_resume": [FIRST], SECOND: {"answer": CODE["answer"]}}, "review-1": CLEAN}, provider="auto")
    r = w.build()
    assert (r["state"], r["result"]) == ("pr", "clean after round 1"), w.out
    assert [(c["label"], c["program"], c["resumed"]) for c in w.calls()] == [("impl-1", FIRST, False), ("impl-1", FIRST, True), ("impl-1", SECOND, False), ("review-1", SECOND, False)]
    assert w.git("log", "--format=%s", f"{w.start}..t-1-x").splitlines().count("impl-1") == 1 and "old/t-1-x-impl-1-" in w.git("branch", "--list", "old/*")


def test_a_run_that_continues_asks_each_session_on_its_own_provider(tmp_path):
    """Round 1 ran on the first provider. Then that provider is near its limit: the fix and the second review run on the next one, and the record has the provider of each session."""
    bug = {"id": "F-1", "type": "bug", "where": "src/a.py:1", "problem": "x is wrong", "rule": "Done when 1", "evidence": "e"}
    w = World(tmp_path, {"impl-1": CODE, "review-1": {"answer": {"version": "1.24.0", "verdict": "findings", "findings": [bug]}},
                         "impl-2": {"files": {"src/a.py": "y\n"}, "answer": {"status": "done", "fixed": ["F-1"]}}, "review-2": CLEAN}, provider="auto")
    switch = f'if label == "review-1":\n    f = tmp / ".config" / "shipit" / "usage.json"\n    d = json.loads(f.read_text())\n    d["{FIRST}"]["limits"][0]["percent"] = 96\n    f.write_text(json.dumps(d))\n'
    program = tmp_path / "bin" / FIRST
    program.write_text(program.read_text().replace('(tmp / f"at-{label}").touch()\n', switch + '(tmp / f"at-{label}").touch()\n'))
    r = w.build()
    assert (r["state"], r["result"]) == ("pr", "clean after round 2"), w.out
    assert sessions_of(w) == [("impl-1", FIRST, False), ("review-1", FIRST, False), ("impl-2", SECOND, False), ("review-2", SECOND, False)]
    assert f"sessions of {providers.name(FIRST)} and {providers.name(SECOND)}" in (w.R / "report.md").read_text()


# ---------------------------------------------------------------- a typed skill


def test_a_typed_skill_starts_in_the_next_provider_and_says_why(usage, monkeypatch, capsys, tmp_path):
    usage({FIRST: 95, SECOND: 5})
    calls = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(roles, "update_plugin", lambda: None)
    monkeypatch.setattr(roles.providers, "missing", lambda provider=None: "")
    monkeypatch.setattr(roles.os, "execvpe", lambda program, args, env: calls.append((program, args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", "grill", "chunk", "3"])
    roles.main()
    program, args, env = calls[0]
    assert program == providers.PROVIDERS[SECOND]["program"] and providers.model(MODES["grill"]["level"], SECOND) in args
    assert f"grill starts in {providers.name(SECOND)}, because {providers.name(FIRST)} is at 95 % of its usage limit." in capsys.readouterr().out
