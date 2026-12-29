"""Free tests of the usage in the app home/, with a false claude and codex. Run: uv run --with pytest pytest tests/test_usage.py"""
import json
import threading
import time

import pytest

from home_world import claude_limit, codex_limits
from test_home import h, until, w  # noqa: F401  (the fixtures)

import usage  # noqa: E402


@pytest.fixture
def u(w, tmp_path):  # noqa: F811
    """The usage with no app. told: each (name, error) that the app gets."""
    told = []
    x = usage.Usage(tmp_path, lambda *a: told.append(a))
    x.told = told
    return x


def read(u, name="claude"):
    """One read now, also when its time did not come."""
    n = len(u.told)
    u.all.setdefault(name, {"next": 0, "fails": 0, "busy": False})["next"] = 0
    u.look([name])
    until(lambda: len(u.told) > n)
    return u.about(name)


def wait(u, name="claude"):
    return u.all[name]["next"] - time.time()


def test_claude_shows_each_limit_with_its_name_and_its_end(u, w):  # noqa: F811
    x = read(u)
    assert [(r["name"], r["percent"]) for r in x["limits"]] == [("Current session", 62), ("Current week (all models)", 35), ("Current week (Fable)", 88)]
    assert abs(x["limits"][0]["resets"] - time.time() - 2 * 3600) < 60 and abs(x["at"] - time.time()) < 10 and x["error"] == ""
    call = w.calls("claude")[-1]
    assert call["key"] is None and "--no-session-persistence" in call["claude"]


def test_codex_shows_its_own_limits(u, w):  # noqa: F811
    assert [(r["name"], r["percent"]) for r in read(u, "codex")["limits"]] == [("5h limit", 17), ("Weekly limit", 48)]
    assert [m["method"] for m in w.calls("codex") if "method" in m] == ["initialize", "initialized", "account/rateLimits/read"]  # no thread, so no model


def test_a_second_codex_limit_has_its_name(u, w):  # noqa: F811
    said = codex_limits(1, 2)
    said["result"]["rateLimitsByLimitId"]["x"] = {"limitName": "Small model", "primary": {"usedPercent": 5, "windowDurationMins": 60, "resetsAt": None}, "secondary": None}
    w.set_usage([], said)
    assert read(u, "codex")["limits"][-1] == {"name": "Small model: 1h limit", "percent": 5, "resets": None}


def test_a_limit_that_the_plan_does_not_have_does_not_show(u, w):  # noqa: F811
    w.set_usage([claude_limit("session", 0, 2)], None)
    assert [(r["name"], r["percent"]) for r in read(u)["limits"]] == [("Current session", 0)]
    w.set_usage([], None)
    assert read(u)["limits"] == []


def test_a_limit_with_no_number_stays_with_no_number(u, w):  # noqa: F811
    w.set_usage([claude_limit("session", None, 2)], None)
    assert read(u)["limits"][0]["percent"] is None


def test_a_full_limit(u, w):  # noqa: F811
    w.set_usage([claude_limit("session", 100, 2)], None)
    assert read(u)["limits"][0]["percent"] == 100


@pytest.mark.parametrize("name", ["claude", "codex"])
def test_a_source_that_fails_gives_no_number(u, w, name):  # noqa: F811
    w.set_usage(None, {"error": {"code": -32600, "message": "too many requests"}})
    assert read(u, name) == {"limits": None, "at": None, "error": f"{usage.NAMES[name]} did not give the numbers."}


def test_a_failure_keeps_the_last_numbers_with_their_time_and_the_next_reads_come_later(u, w):  # noqa: F811
    good = read(u)
    assert 290 < wait(u) <= usage.EVERY
    w.set_usage(None, None)
    waits = []
    for _ in range(5):
        x = read(u)
        waits.append(round(wait(u) / 60))
    assert (x["limits"], x["at"]) == (good["limits"], good["at"]) and x["error"] and waits == [10, 20, 40, 60, 60]
    w.set_usage([claude_limit("session", 7, 2)], None)
    assert read(u)["error"] == "" and wait(u) <= usage.EVERY


def test_a_read_comes_soon_after_a_limit_starts_again(u, w):  # noqa: F811
    w.set_usage([claude_limit("session", 9, 0.04)], None)  # in 144 seconds
    read(u)
    assert 135 < wait(u) < 155
    w.set_usage([claude_limit("session", 9, 0.001)], None)
    read(u)
    assert 55 < wait(u) <= usage.SOON


def test_a_look_before_the_time_starts_no_program(u, w):  # noqa: F811
    read(u)
    n = len(w.calls("claude"))
    for _ in range(3):
        u.look(["claude"])
    assert len(w.calls("claude")) == n and not u.all["claude"]["busy"]


def test_a_program_that_never_answers_is_stopped(u, w, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(usage, "TIMEOUT", 0.5)
    (tmp_path / "bin" / "claude").write_text("#!/bin/sh\nexec sleep 60\n")
    assert read(u)["error"] and not u.all["claude"]["busy"]


def test_the_window_gets_the_numbers_only_of_a_provider_that_is_signed_in(h, w):  # noqa: F811
    w.set_usage([claude_limit("session", 5, 2)], None)
    h.check_accounts()
    q = h.windows.add()
    h.usage.look(h.signed_in())
    event = until(lambda: next((e for e in iter(lambda: q.get(timeout=5), None) if e["type"] == "usage"), None))
    assert event["usage"]["claude"]["limits"][0]["percent"] == 5 and event["usage"]["claude"]["name"] == "Claude" and set(event["usage"]) == {"claude"}
    assert h.get("start", {})["usage"] == h.all_usage() == event["usage"]


def test_after_a_sign_out_the_numbers_go_away(h, w, tmp_path):  # noqa: F811
    h.check_accounts()
    h.usage.look(["codex"])
    until(lambda: h.all_usage()["codex"]["limits"])
    w.set_usage([], None)  # codex is signed out now, so its read fails
    h.usage.all["codex"]["next"] = 0
    h.usage.look(["codex"])
    until(lambda: "codex" not in h.all_usage())
    assert "codex" not in h.usage.all


def test_a_new_sign_in_shows_no_number_of_the_old_account(h):  # noqa: F811
    h.check_accounts()
    h.usage.look(["claude"])
    until(lambda: h.all_usage()["claude"]["limits"])
    h.login_changed("claude", {"running": True, "link": "", "error": ""})
    assert h.all_usage()["claude"]["limits"]
    h.login_changed("claude", {"running": False, "link": "", "error": ""})
    assert h.all_usage()["claude"]["limits"] is None


def test_nobody_looks_so_the_app_reads_nothing(h, w, monkeypatch):  # noqa: F811
    looks = []
    monkeypatch.setattr(h.usage, "look", looks.append)
    monkeypatch.setattr(h.wake, "wait", lambda _: (_ for _ in ()).throw(SystemExit))  # one round
    h.check_accounts()
    with pytest.raises(SystemExit):
        h.watch()
    assert looks == []
    h.windows.add()
    with pytest.raises(SystemExit):
        h.watch()
    assert looks == [["claude", "codex"]]


class Clock:
    """A false clock for usage.py. As on the Mac, monotonic() stops during a sleep."""

    def __init__(self):
        self.wall, self.awake = 1_000_000.0, 500.0

    def time(self):
        return self.wall

    def monotonic(self):
        return self.awake

    def sleep(self, seconds):
        self.wall += seconds

    def pass_awake(self, seconds):
        self.wall, self.awake = self.wall + seconds, self.awake + seconds

    def run(self, u, seconds):
        """Stay awake, and look every 3 seconds, as watch() does."""
        for _ in range(seconds // 3):
            self.pass_awake(3)
            u.look(u.names)
            until(lambda: not u.hold.is_set() or not any(x["busy"] for x in u.all.values()))


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(usage, "time", c)
    return c


@pytest.fixture
def failing(clock, tmp_path, monkeypatch):
    """A Usage whose reads all fail. reads: the name of each read. hold: clear it to keep a read running."""
    reads, hold = [], threading.Event()
    hold.set()

    def fail(name):
        reads.append(name)
        hold.wait(5)
        raise OSError("no network")

    for name in usage.NAMES:
        monkeypatch.setitem(usage.READ, name, lambda folder, name=name: fail(name))
    u = usage.Usage(tmp_path, lambda *a: None)
    u.names, u.reads, u.hold = list(usage.NAMES), reads, hold
    return u


def fail_often(u, clock):
    """Five failures of each provider, so the wait is the longest one."""
    for _ in range(5):
        clock.pass_awake(usage.MOST)
        clock.run(u, 3)
    assert [x["fails"] >= 5 for x in u.all.values()] == [True, True]
    u.reads.clear()


def test_after_a_sleep_each_provider_is_read_again_within_a_minute(failing, clock):
    fail_often(failing, clock)
    clock.sleep(20 * 60)
    clock.run(failing, 60)
    assert sorted(failing.reads) == sorted(usage.NAMES)


def test_with_no_sleep_the_waits_grow_up_to_an_hour(failing, clock):
    failing.names, waits = ["claude"], []
    clock.run(failing, 3)
    for _ in range(5):
        waits.append(round((failing.all["claude"]["next"] - clock.time()) / 60))
        n = len(failing.reads)
        clock.run(failing, waits[-1] * 60 - 3)
        assert len(failing.reads) == n
        clock.run(failing, 3)
        assert len(failing.reads) == n + 1
    assert waits == [10, 20, 40, 60, 60]


def test_short_wakes_cause_no_read_and_keep_the_wait(failing, clock):
    fail_often(failing, clock)
    before = {name: (x["fails"], x["next"]) for name, x in failing.all.items()}
    for _ in range(3):
        clock.sleep(17 * 60)
        clock.run(failing, 18)  # each wake is shorter than AWAKE, but all of them together are longer
    assert failing.reads == [] and {name: (x["fails"], x["next"]) for name, x in failing.all.items()} == before


def test_a_read_that_runs_at_the_reset_does_not_start_again_and_its_failure_does_not_make_the_wait_long(failing, clock):
    fail_often(failing, clock)
    failing.hold.clear()
    clock.sleep(usage.MOST)
    clock.run(failing, 3)  # the time of each provider came, so a read starts and stays
    until(lambda: len(failing.reads) == 2)
    clock.sleep(20 * 60)
    clock.run(failing, 60)  # the reset is in this time
    assert len(failing.reads) == 2
    failing.hold.set()
    until(lambda: not any(x["busy"] for x in failing.all.values()))
    clock.run(failing, 63)
    assert sorted(failing.reads) == sorted([*usage.NAMES] * 2)
