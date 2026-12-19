"""Free tests for the loop of skills/shipit/wave.py, with a fake `claude` and `gh`. Run: uv run --with pytest pytest tests/test_wave_loop.py

Each test has a temporary repo `app`, a second clone `owner` that merges, and sessions that sleep for a short time.
The fake sessions write each start and end to events.log. The fake gh reads the open PRs from prs.json.
"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import fcntl, json, os, subprocess, sys, time
from pathlib import Path
tmp, prompt = Path(os.environ["FAKE"]), sys.argv[2]
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
plan = prompt.startswith("/irs:implementme")
tid = prompt.split()[1] if plan else "T-" + git("branch", "--show-current").split("-")[1]
cfg = json.loads((tmp / "cfg.json").read_text())[tid]
def event(text):
    with (tmp / "events.log").open("a") as f:
        f.write(f"{time.time()} {'plan' if plan else 'build'} {tid} {text}\n")
event("start")
time.sleep(cfg.get("plan" if plan else "build", 0.2))
if plan and not cfg.get("plan_fails"):
    git("checkout", "-q", "-b", f"t-{tid[2:]}-x")
    files = "".join(f"- touch: `{f}` (edit): x\n" for f in cfg.get("touch", []))
    Path("IMPLEMENTME.md").write_text(f"# {tid}\nissue: none\n\n## Files\n{files}\n## Questions\n- {cfg.get('questions', 'none')}\n")
if not plan:
    run_dir = (Path(git("rev-parse", "--git-common-dir")) / "shipit" / tid).resolve()
    result = cfg.get("result", "pr")
    if result != "no report":
        (run_dir / "report.md").write_text(f"| result | {'clean after round 1' if result == 'pr' else 'not clean (round 2 findings)'} |\n")
    if result == "pr":
        Path("IMPLEMENTME.md").unlink()  # as shipit build step 7
        with (tmp / "prs.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            prs = json.loads((tmp / "prs.json").read_text())
            prs.append({"number": int(tid[2:]), "url": f"https://x/pull/{tid[2:]}", "headRefName": git("branch", "--show-current"),
                        "files": [{"path": f} for f in cfg.get("touch", [])]})
            (tmp / "prs.new").write_text(json.dumps(prs))
            (tmp / "prs.new").replace(tmp / "prs.json")  # a reader never sees half a file
event("end")
print(json.dumps({"result": "done", "total_cost_usd": 1}))
'''

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a, prs = sys.argv[1:], json.loads((Path(os.environ["FAKE"]) / "prs.json").read_text())
if a[:2] == ["repo", "view"]:
    print("me/app")
elif "--head" in a:
    print(next((p["url"] for p in prs if p["headRefName"] == a[a.index("--head") + 1]), ""))
else:
    print(json.dumps(prs if "open" in a else []))
'''


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


FAKE_OSASCRIPT = '#!/bin/sh\nfor a; do :; done; echo "$a" >> "$FAKE/notify.log"\n'


class World:
    def __init__(self, tmp, plan, cfg):
        self.tmp, self.app, self.owner = tmp, tmp / "app", tmp / "owner"
        git(tmp, "init", "-q", "--bare", "-b", "main", "app.git")
        git(tmp, "clone", "-q", "app.git", "app")
        git(self.app, "checkout", "-q", "-B", "main")
        (self.app / "plan.md").write_text("### Chunk 1: Example | status: ready\n" + "".join(f"- [ ] {line}\n\n" for line in plan))
        (self.app / "src").mkdir()
        for name in "abc":
            (self.app / "src" / f"{name}.py").write_text("1\n")
        git(self.app, "add", ".")
        git(self.app, "commit", "-q", "-m", "start")
        git(self.app, "push", "-q", "-u", "origin", "main")
        git(tmp, "clone", "-q", "app.git", "owner")
        (tmp / "bin").mkdir()
        for name, text in (("claude", FAKE_CLAUDE), ("gh", FAKE_GH), ("osascript", FAKE_OSASCRIPT)):
            (tmp / "bin" / name).write_text(text)
            (tmp / "bin" / name).chmod(0o755)
        (tmp / "cfg.json").write_text(json.dumps(cfg))
        (tmp / "prs.json").write_text("[]")
        (tmp / "events.log").write_text("")
        self.proc = None

    def start(self):
        code = (f"import json, sys; sys.path.insert(0, {str(SHIPIT)!r}); import wave; wave.POLL = 0.2; wave.RUN_TIMEOUT = 3\n"
                "try:\n    wave.main()\nexcept wave.Stop as e:\n    print(json.dumps({'stop': str(e)})); sys.exit(1)\n")
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "HOME": str(self.tmp), "FAKE": str(self.tmp),
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        self.proc = subprocess.Popen([sys.executable, "-c", code], cwd=self.app, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return self.proc

    def end(self, proc=None):
        out, err = (proc or self.proc).communicate(timeout=30)
        assert not err, err
        return json.loads(out)

    def events(self):
        """[(time, "plan" | "build", item, "start" | "end")]"""
        return [(float(t), kind, tid, what) for t, kind, tid, what in (x.split() for x in (self.tmp / "events.log").read_text().splitlines())]

    def count(self, kind, tid, what="start"):
        return sum(1 for e in self.events() if e[1:] == (kind, tid, what))

    def at(self, kind, tid, what="start"):
        return next(e[0] for e in self.events() if e[1:] == (kind, tid, what))

    def until(self, test, seconds=20):
        end = time.time() + seconds
        while not test():
            assert time.time() < end, f"timeout. events: {self.events()} log: {self.log()}"
            time.sleep(0.05)

    def pr_open(self, tid):
        return any(p["number"] == int(tid[2:]) for p in json.loads((self.tmp / "prs.json").read_text()))

    def log(self):
        path = self.app / ".git" / "shipit" / "wave.log"
        return path.read_text() if path.exists() else ""

    def merge(self, tid, change=()):
        """The owner merges the PR of an item: main gets the check in plan.md and the changed files."""
        git(self.owner, "pull", "-q")
        plan = self.owner / "plan.md"
        plan.write_text(plan.read_text().replace(f"[ ] {tid}:", f"[x] {tid}:"))
        for f in change:
            (self.owner / f).write_text(f"{tid}\n")
        git(self.owner, "commit", "-q", "-am", f"{tid} (#{tid[2:]})")
        git(self.owner, "push", "-q")
        with (self.tmp / "prs.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            prs = json.loads((self.tmp / "prs.json").read_text())
            (self.tmp / "prs.new").write_text(json.dumps([p for p in prs if p["number"] != int(tid[2:])]))
            (self.tmp / "prs.new").replace(self.tmp / "prs.json")
        return time.time()


@pytest.fixture
def world(tmp_path):
    made = []

    def make(plan, cfg):
        made.append(World(tmp_path, plan, cfg))
        return made[0]

    yield make
    for w in made:
        if w.proc and w.proc.poll() is None:
            w.proc.kill()


def states(out):
    return {i["item"]: i["state"] for i in out["items"]}


def test_item_builds_when_its_own_plan_is_ready_and_a_held_item_starts_after_the_merge(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: none)"], {
        "T-1": {"plan": 0.2, "build": 0.4, "touch": ["src/a.py"]},
        "T-2": {"plan": 2.5, "touch": ["src/b.py"]},
        "T-3": {"plan": 0.9, "touch": ["src/c.py", "src/a.py"]},
    })
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    assert w.at("build", "T-1") < w.at("plan", "T-2", "end")  # T-1 did not wait for the planning of T-2
    assert w.pr_open("T-1") and not w.count("build", "T-3")  # T-3 waits: T-1 changes src/a.py and its PR is open
    assert "T-3: held: edits the same files as T-1" in w.log()
    merged = w.merge("T-1", change=["src/a.py"])
    w.until(lambda: w.pr_open("T-3"))
    assert w.at("build", "T-3") > merged
    assert w.count("plan", "T-3") == 2  # main changed src/a.py, so the old plan of T-3 was not valid
    w.merge("T-2")
    w.merge("T-3")
    assert states(w.end()) == {"T-1": "merged", "T-2": "merged", "T-3": "merged"}  # it ended by itself
    assert w.count("plan", "T-1") == w.count("build", "T-1") == w.count("build", "T-3") == 1


def test_held_item_keeps_a_valid_plan_and_the_stop_file_ends_the_run(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: T-2)"], {
        "T-1": {"touch": ["src/a.py"]},
        "T-2": {"plan": 0.6, "build": 1.5, "touch": ["src/a.py", "src/b.py"]},
        "T-3": {},
    })
    w.start()
    w.until(lambda: w.pr_open("T-1") and "T-2: held" in w.log())
    w.merge("T-1")  # this merge changed no file that the plan of T-2 names
    w.until(lambda: w.count("build", "T-2"))
    (w.app / ".git" / "shipit" / "wave-stop").touch()
    out = w.end()
    assert states(out) == {"T-1": "merged", "T-2": "PR, no CI"}  # the build that ran came to its end
    assert w.count("plan", "T-2") == 1  # the plan was not paid for twice
    assert out["items"][1]["sessions"] == {"implementme": {"usd": 1, "calls": None, "minutes": 0.0, "cache": "none"}, "shipit": {"usd": 1, "calls": None, "minutes": 0.0, "cache": "none"}}
    w.merge("T-2")
    w.start()  # the stop file does not stop the next start
    w.until(lambda: w.pr_open("T-3"))
    w.merge("T-3")
    assert states(w.end()) == {"T-3": "merged"}


def test_failed_and_not_clean_items_stop_once_and_the_other_items_continue(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: none)", "T-4: d (after: none)", "T-5: e (after: T-4)", "T-6: f (after: none)"], {
        "T-1": {"plan_fails": True},
        "T-2": {"result": "no report"},
        "T-3": {"result": "not clean"},
        "T-4": {"build": 0.5},
        "T-5": {},
        "T-6": {"questions": "Q-1: which one?"},
    })
    w.start()
    w.until(lambda: w.pr_open("T-4"))
    w.merge("T-4")  # a merge in the middle: T-5 starts by itself
    w.until(lambda: w.pr_open("T-5"))
    w.merge("T-5")
    out = w.end()
    assert states(out) == {"T-1": "failed", "T-2": "no PR", "T-3": "no PR", "T-4": "merged", "T-5": "merged", "T-6": "needs you"}
    assert w.count("plan", "T-1") == w.count("build", "T-2") == w.count("build", "T-3") == w.count("plan", "T-6") == 1  # no second try in the same run
    assert (w.app / ".git" / "shipit" / "T-2" / "wave-failure.md").exists()
    w.start()  # the next start does not build the not-clean item again: the skills did not change
    assert states(w.end())["T-3"] == "not clean" and w.count("build", "T-3") == 1


def test_restart_after_a_kill_does_not_lose_or_double_work(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: none)"], {
        "T-1": {"build": 3, "touch": ["src/a.py"]},
        "T-2": {"touch": ["src/b.py"]},
        "T-3": {"plan": 0.5, "touch": ["src/a.py"]},
    })
    first = w.start()
    w.until(lambda: w.pr_open("T-2") and "T-3: held" in w.log())
    first.send_signal(signal.SIGKILL)  # the build session of T-1 stays alive
    first.wait()
    out, _ = w.start().communicate(timeout=30)  # a start while that session runs does nothing
    assert "A wave already runs" in json.loads(out)["stop"] and "wave-stop" in out
    w.until(lambda: w.pr_open("T-1"))
    time.sleep(0.3)  # the session ends just after it opens the PR
    second = w.start()
    w.until(lambda: "T-1: PR open" in w.log() and "T-2: PR open" in w.log())
    assert not (w.tmp / "app-worktrees" / "T-1").exists()
    w.merge("T-1")
    w.until(lambda: w.pr_open("T-3"))
    w.merge("T-2")
    w.merge("T-3")
    assert states(w.end(second)) == {"T-3": "merged"}
    assert [w.count(kind, t) for kind in ("plan", "build") for t in ("T-1", "T-2", "T-3")] == [1] * 6


def test_the_items_of_a_chunk_start_after_the_merge_of_the_plan_pr(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {}, "T-2": {}})
    plan = w.app / "plan.md"  # as /irs:ready leaves it: main has a draft plan, and the plan PR has the ready plan
    ready = plan.read_text()
    plan.write_text(ready.replace("status: ready", "status: draft"))
    git(w.app, "commit", "-q", "-am", "draft")
    git(w.app, "push", "-q")
    git(w.app, "branch", "plan-chunk-1")
    (w.tmp / "prs.json").write_text(json.dumps([{"number": 9, "url": "https://x/pull/9", "headRefName": "plan-chunk-1", "files": [{"path": "plan.md"}]}]))
    w.start()
    w.until(lambda: "chunk 1: plan PR: #9" in w.log())
    time.sleep(0.5)
    assert w.proc.poll() is None and not w.events()  # it waits for the owner
    git(w.owner, "pull", "-q")
    (w.owner / "plan.md").write_text(ready)
    git(w.owner, "commit", "-q", "-am", "Plan: chunk 1 ready (#9)")
    (w.tmp / "prs.json").write_text("[]")
    git(w.owner, "push", "-q")
    w.until(lambda: w.pr_open("T-1") and w.pr_open("T-2"))  # both start at once
    w.merge("T-1")
    w.merge("T-2")
    assert states(w.end()) == {"T-1": "merged", "T-2": "merged"}
    assert "plan-chunk-1" not in git(w.app, "branch")


def test_two_items_that_add_a_migration_do_not_build_at_the_same_time(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {
        "T-1": {"touch": ["src/migrations/004_a.sql"]},
        "T-2": {"plan": 0.6, "touch": ["src/migrations/004_b.sql"]},
    })
    w.start()
    w.until(lambda: w.pr_open("T-1") and "T-2: held: edits the same files as T-1" in w.log())
    (w.owner / "src" / "migrations").mkdir()
    (w.owner / "src" / "migrations" / "004_a.sql").write_text("x")
    git(w.owner, "add", ".")
    w.merge("T-1")
    w.until(lambda: w.pr_open("T-2"))
    assert w.count("plan", "T-2") == 2  # the new plan sees that number 004 is taken
    w.merge("T-2")
    w.end()


@pytest.mark.skipif(sys.platform != "darwin", reason="a macOS notification")
def test_the_owner_gets_one_notification_for_each_pr(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    w.start()
    w.until(lambda: w.pr_open("T-1") and (w.tmp / "notify.log").exists())
    time.sleep(0.6)  # more looks at the same open PR
    w.merge("T-1")
    w.end()
    assert (w.tmp / "notify.log").read_text() == "T-1: PR, no CI\n"


def test_at_most_four_items_run_or_wait_for_a_merge(world):
    ids = [f"T-{n}" for n in range(1, 7)]
    w = world([f"{t}: x (after: none)" for t in ids], {t: {"touch": [f"src/{t}.py"]} for t in ids})
    w.start()
    w.until(lambda: all(w.pr_open(t) for t in ids[:4]))
    w.until(lambda: "T-5: waiting: 4 items" in w.log() and "T-6: waiting: 4 items" in w.log())
    time.sleep(0.6)  # three more looks: the open PRs keep their places
    assert not w.count("plan", "T-5") and not w.count("plan", "T-6")
    w.merge("T-1")
    w.until(lambda: w.pr_open("T-5"))
    assert not w.count("plan", "T-6")
    for t in ids[1:5]:
        w.merge(t)
    w.until(lambda: w.pr_open("T-6"))
    w.merge("T-6")
    assert states(w.end()) == {t: "merged" for t in ids}


def add_pr(w, tid, branch=None, number=None):
    """The owner opens a PR by hand."""
    with (w.tmp / "prs.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prs = json.loads((w.tmp / "prs.json").read_text())
        prs.append({"number": number or int(tid[2:]), "url": "https://x/pull/0", "headRefName": branch or f"t-{tid[2:]}-x", "files": []})
        (w.tmp / "prs.new").write_text(json.dumps(prs))
        (w.tmp / "prs.new").replace(w.tmp / "prs.json")


def close_prs(w):
    (w.tmp / "prs.new").write_text("[]")
    (w.tmp / "prs.new").replace(w.tmp / "prs.json")


def test_work_that_is_not_committed_stays_when_the_owner_opens_the_pr(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {"result": "not clean"}, "T-2": {}})
    w.start()
    w.until(lambda: w.pr_open("T-2") and "T-1: no PR" in w.log())
    new = w.tmp / "app-worktrees" / "T-1" / "src" / "new.py"
    new.write_text("not committed")
    add_pr(w, "T-1")
    w.until(lambda: "T-1: PR open" in w.log())
    time.sleep(0.6)
    assert new.read_text() == "not committed"


def test_a_pr_that_the_owner_closes_does_not_start_a_build_from_zero(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    add_pr(w, "T-1")  # from an earlier run
    w.start()
    w.until(lambda: "T-1: PR open" in w.log())
    close_prs(w)
    assert states(w.end()) == {"T-1": "PR closed"} and not w.events()


def test_a_closed_pr_of_this_run_shows_as_closed(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    w.start()
    w.until(lambda: "T-1: PR, no CI" in w.log())
    time.sleep(0.5)
    close_prs(w)
    assert states(w.end()) == {"T-1": "PR closed"} and w.count("build", "T-1") == 1


def test_a_git_command_that_hangs_pauses_the_loop_and_tells_the_owner(world):
    import shutil
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    (w.tmp / "bin" / "git").write_text(f'#!/bin/sh\nif [ "$1" = fetch ] && [ -e "$FAKE/hang" ]; then sleep 60; fi\nexec {shutil.which("git")} "$@"\n')
    (w.tmp / "bin" / "git").chmod(0o755)
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    (w.tmp / "hang").touch()
    w.until(lambda: "wave: paused: git fetch" in w.log() and "asks for a password" in w.log())
    (w.tmp / "hang").unlink()
    w.merge("T-1")
    assert states(w.end()) == {"T-1": "merged"}  # it continued by itself


def test_a_plan_pr_with_no_local_branch_is_seen(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    (w.owner / "plan.md").write_text((w.owner / "plan.md").read_text().replace("status: ready", "status: draft"))
    git(w.owner, "commit", "-q", "-am", "draft")
    git(w.owner, "push", "-q")
    add_pr(w, "", branch="plan-chunk-1", number=9)
    w.start()
    w.until(lambda: "chunk 1: plan PR: #9" in w.log())
    close_prs(w)
    w.end()
