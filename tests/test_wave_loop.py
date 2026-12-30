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

import pytest

import home_world  # noqa: F401  (it adds skills/shipit to the path)
from wave_program import SHIPIT, wave_program  # noqa: F401  (SHIPIT: for test_wave_loop_gaps.py)

import holds  # noqa: E402

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import fcntl, json, os, re, subprocess, sys, time
from pathlib import Path
tmp, prompt = Path(os.environ["FAKE"]), sys.stdin.read()
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
on = sys.argv[sys.argv.index("--on") + 1] if "--on" in sys.argv else None
plan = os.environ.get("IRS_ROLE") == "planner"
tid = re.search(r"(?s)<item>\n- \[ \] (T-\d+)", prompt)[1] if plan else "T-" + git("branch", "--show-current").split("-")[1]
cfg = json.loads((tmp / "cfg.json").read_text())[tid]
def event(text):
    with (tmp / "events.log").open("a") as f:
        f.write(f"{time.time()} {'plan' if plan else 'build'} {tid} {text}\n")
def write_review(run_dir):
    proof = {"item": "Done when 1", "kind": "test", "command": "pytest", "output": "1 passed", "fails_without": "pytest -> 1 failed"}
    review = {"verdict": "clean", "head": git("rev-parse", "HEAD"), "owner_review": {"needed": "no", "reason": "small"}, "proof": [proof]}
    (run_dir / "security-1.json").write_text(json.dumps({"verdict": "clean"}))
    (run_dir / "review-1.json").write_text(json.dumps({**review, **cfg.get("review", {})}))
event("start")
time.sleep(cfg.get("plan" if plan else "build", 0.2))
if plan and not cfg.get("plan_fails"):
    git("checkout", "-q", "-b", f"t-{tid[2:]}-x")
    files = "".join(f"- touch: `{f}` (edit): x\n" for f in cfg.get("touch", [f"src/{tid}.py"]))
    Path("IMPLEMENTME.md").write_text(f"# {tid}\nissue: none\n\n## Files\n{files}\n## Questions\n- {cfg.get('questions', 'none')}\n")
if not plan:
    run_dir = (Path(git("rev-parse", "--git-common-dir")) / "shipit" / tid).resolve()
    result = cfg.get("result", "pr")
    state = json.loads((run_dir / "state.json").read_text()) if (run_dir / "state.json").exists() else {}
    if on and result == "pr":  # as build.py: a commit on the open PR, and no PR of its own yet
        assert git("rev-parse", "HEAD") == on
        for name, text in cfg.get("write", {}).items():
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            Path(name).write_text(text)
            git("add", name)
        git("commit", "-q", "--allow-empty", "-m", "work on the PR")
        write_review(run_dir)
        (run_dir / "IMPLEMENTME.md").write_text(Path("IMPLEMENTME.md").read_text())
        (run_dir / "state.json").write_text(json.dumps({"on": on}))
        result = "built"
    if result == "pr":
        if state.get("on"):
            sys.path.insert(0, os.environ["SHIPIT"])
            import on_pr
            commit = on_pr.move_to_main(Path.cwd(), state["on"], git("branch", "--show-current"))
            if not commit:
                (run_dir / "result.json").write_text(json.dumps({"state": "outdated", "reason": "the same lines"}))
                sys.exit(event("end"))
            git("merge", "-q", "--ff-only", commit)
            Path("plan.md").write_text(Path("plan.md").read_text().replace(f"[ ] {tid}:", f"[x] {tid}:"))
            git("commit", "-q", "-am", f"{tid}: done")
            git("push", "-q", "origin", "HEAD")
        elif cfg.get("write"):  # a real commit, a review, then build step 7
            for name, text in cfg["write"].items():
                Path(name).parent.mkdir(parents=True, exist_ok=True)
                Path(name).write_text(text)
                git("add", name)
            git("commit", "-q", "-m", "work")
            write_review(run_dir)
            Path("plan.md").write_text(Path("plan.md").read_text().replace(f"[ ] {tid}:", f"[x] {tid}:"))
            git("commit", "-q", "-am", f"{tid}: done")
            git("push", "-q", "origin", "HEAD")
            if cfg.get("draft"):  # a managed PR that is a draft, as build.py opens it
                record = Path(git("rev-parse", "--git-common-dir")) / "shipit" / "drafts" / f"{int(tid[2:])}.json"
                record.parent.mkdir(parents=True, exist_ok=True)
                record.write_text(json.dumps({"branch": git("branch", "--show-current"), "approved": git("rev-parse", "HEAD"), "due": True, "next": ""}))
                (tmp / "draft").touch()
                (tmp / "ready-fails").touch()
        Path("IMPLEMENTME.md").unlink()  # as shipit build step 7
        with (tmp / "prs.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            prs = json.loads((tmp / "prs.json").read_text())
            prs.append({"number": int(tid[2:]), "url": f"https://x/pull/{tid[2:]}", "headRefName": git("branch", "--show-current"),
                        "files": [{"path": f} for f in cfg.get("touch", [])]})
            (tmp / "prs.new").write_text(json.dumps(prs))
            (tmp / "prs.new").replace(tmp / "prs.json")  # a reader never sees half a file
    ends = {"pr": {"result": "clean after round 1", "url": f"https://x/pull/{tid[2:]}", "checks": "checks: pass" if Path(".github/workflows").exists() else "checks: none (repo has no CI)"}}
    if result in ("not clean", "andon", "failing"):  # as build.py: the plan as it is at the end
        sys.path.insert(0, os.environ["SHIPIT"])
        import run_record
        saved = {**state, **({"on": on} if on else {}), "settled": run_record.plan_hash(Path("IMPLEMENTME.md").read_text())}
        (run_dir / "state.json").write_text(json.dumps(saved))
    if result != "no result":
        (run_dir / "result.json").write_text(json.dumps({"state": result, "reason": "round 3 findings", "next": "Ask Claude", "usd": 1, "minutes": 2, **ends.get(result, {})}))
event("end")
print(json.dumps({"result": "done", "total_cost_usd": 1}))
'''

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
import fcntl, subprocess
tmp = Path(os.environ["FAKE"])
a, prs = sys.argv[1:], json.loads((tmp / "prs.json").read_text())
git = lambda *x, cwd=tmp / "app.git": subprocess.run(["git", *x], cwd=cwd, capture_output=True, text=True).stdout.strip()
with (tmp / "gh.log").open("a") as f:
    f.write(json.dumps(a) + "\n")
for p in prs:
    p.setdefault("title", p["headRefName"])
    p.setdefault("headRefOid", git("rev-parse", "-q", "--verify", p["headRefName"]))
extra = json.loads((tmp / "gh.json").read_text()) if (tmp / "gh.json").exists() else {}
if a[:2] == ["pr", "checks"]:
    print(json.dumps([{"name": "ci", "bucket": "pass", "link": ""}]))
    sys.exit()
if a[:2] == ["pr", "comment"] and (tmp / "hold-at-comment").exists():  # a hold that comes a moment before the merge
    held = tmp / "app" / ".git" / "shipit" / "holds.json"
    held.write_text(json.dumps({"holds": [{"item": "T-1", "reason": "old length", "after": "", "id": 1}]}))
if a[0] == "label" or a[:2] in (["pr", "comment"], ["pr", "edit"]):
    sys.exit()
if a[:2] == ["pr", "view"]:
    p = next((p for p in prs if str(p["number"]) == a[2]), None)
    if p is not None and (tmp / "draft").exists():
        extra = {"isDraft": True, "state": "OPEN", **extra}
    if p is None:  # not open: the owner closed it
        if (tmp / "gh-fails").exists():
            sys.exit("error connecting to api.github.com")
        print(json.dumps({"number": int(a[2]), "state": "CLOSED"}))
        sys.exit()
    behind = subprocess.run(["git", "merge-base", "--is-ancestor", "main", p["headRefOid"]], cwd=tmp / "app.git").returncode
    print(json.dumps({**p, "baseRefName": "main", "isDraft": False, "mergeStateStatus": "BEHIND" if behind else "CLEAN", "labels": [], "reviews": [], "comments": [],
                      "statusCheckRollup": [{"conclusion": "SUCCESS"}], **extra}))
    sys.exit()
if a[:2] == ["pr", "ready"]:
    if (tmp / "ready-fails").exists():  # one time
        (tmp / "ready-fails").unlink()
        sys.exit("error connecting to api.github.com")
    (tmp / "draft").unlink()
    sys.exit()
if a[:2] == ["pr", "merge"]:  # a squash merge, as on GitHub
    p = next(p for p in prs if str(p["number"]) == a[2])
    if "--match-head-commit" in a and a[a.index("--match-head-commit") + 1] != p["headRefOid"]:
        sys.exit("head changed")
    behind = subprocess.run(["git", "merge-base", "--is-ancestor", "main", p["headRefOid"]], cwd=tmp / "app.git").returncode
    with (tmp / "merges.log").open("a") as f:
        f.write("behind\n" if behind else "newest main\n")
    c = tmp / f"merge-{a[2]}"
    git("clone", "-q", str(tmp / "app.git"), str(c), cwd=tmp)
    git("merge", "-q", "--squash", f"origin/{p['headRefName']}", cwd=c)
    git("commit", "-q", "-m", f"squash (#{a[2]})", cwd=c)
    if subprocess.run(["git", "push", "-q", "origin", "main"], cwd=c).returncode:
        sys.exit("push failed")
    with (tmp / "prs.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        left = [x for x in json.loads((tmp / "prs.json").read_text()) if str(x["number"]) != a[2]]
        (tmp / "prs.new").write_text(json.dumps(left))
        (tmp / "prs.new").replace(tmp / "prs.json")
    sys.exit()
if a[:2] == ["repo", "view"]:
    print("me/app")
elif "--head" in a:
    print(next((p["url"] for p in prs if p["headRefName"] == a[a.index("--head") + 1]), ""))
else:
    print(json.dumps(prs if "open" in a else []))
'''


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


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
        for name, text in (("claude", FAKE_CLAUDE), ("gh", FAKE_GH), ("caffeinate", '#!/bin/sh\necho "$@" >> "$FAKE/awake.log"\n')):
            (tmp / "bin" / name).write_text(text)
            (tmp / "bin" / name).chmod(0o755)
        (tmp / "cfg.json").write_text(json.dumps(cfg))
        (tmp / "prs.json").write_text("[]")
        (tmp / "events.log").write_text("")
        self.proc = None

    def start(self, more=""):
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "HOME": str(self.tmp), "FAKE": str(self.tmp), "SHIPIT": str(SHIPIT),
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        self.proc = subprocess.Popen(wave_program([sys.executable, self.tmp / "bin" / "claude", "build"], f"wave.POLL = 0.2; shell.RUN_TIMEOUT = 3; {more}"), cwd=self.app, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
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
            if time.time() > end:
                ended = self.proc.communicate() if self.proc.poll() is not None else "the wave still runs"
                raise AssertionError(f"timeout. wave: {ended} events: {self.events()} log: {self.log()}")
            time.sleep(0.05)

    def pr_open(self, tid):
        return any(p["number"] == int(tid[2:]) for p in json.loads((self.tmp / "prs.json").read_text()))

    def sessions(self):
        """The process ids of the sessions of the wave that runs, from its lock file."""
        path = self.tmp / ".claude" / "shipit" / "waves" / "me--app.lock"
        return [str(p) for p in json.loads(path.read_text()).get("sessions", [])] if path.exists() else []

    def log(self):
        path = self.app / ".git" / "shipit" / "wave.log"
        return path.read_text() if path.exists() else ""

    def squash(self, tid):
        """The owner merges the real branch of the PR on GitHub."""
        env = {**os.environ, "FAKE": str(self.tmp), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        subprocess.run([str(self.tmp / "bin" / "gh"), "pr", "merge", tid[2:], "--squash"], env=env, check=True)

    def gh(self, *start):
        """The calls of gh that begin with these words, without those of the owner."""
        path = self.tmp / "gh.log"
        calls = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
        return [c for c in calls if c[: len(start)] == list(start)]

    def main(self, name):
        return subprocess.run(["git", "show", f"main:{name}"], cwd=self.tmp / "app.git", capture_output=True, text=True).stdout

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
    assert states(w.end()) == {"T-1": "PR, no CI", "T-2": "PR, no CI", "T-3": "held"}
    assert w.at("build", "T-1") < w.at("plan", "T-2", "end")  # T-1 did not wait for the planning of T-2
    assert not w.count("build", "T-3")  # T-3 waits: T-1 changes src/a.py and its PR is open
    assert "T-3: held: edits the same files as T-1" in w.log()
    merged = w.merge("T-1", change=["src/a.py"])
    w.start()
    w.until(lambda: w.pr_open("T-3"))
    w.end()
    assert w.at("build", "T-3") > merged
    assert w.count("plan", "T-3") == 2  # main changed src/a.py, so the old plan of T-3 was not valid
    assert w.count("plan", "T-1") == w.count("build", "T-1") == w.count("build", "T-3") == 1


def test_held_item_keeps_a_valid_plan_and_the_stop_file_ends_the_run(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: T-2)"], {
        "T-1": {"touch": ["src/a.py"]},
        "T-2": {"plan": 0.6, "build": 1.5, "touch": ["src/a.py", "src/b.py"]},
        "T-3": {},
    })
    w.start()
    assert states(w.end()) == {"T-1": "PR, no CI", "T-2": "held"}
    w.merge("T-1")  # this merge changed no file that the plan of T-2 names
    w.start()
    w.until(lambda: w.count("build", "T-2"))
    (w.app / ".git" / "shipit" / "wave-stop").touch()
    out = w.end()
    assert states(out) == {"T-2": "PR, no CI"}  # the build that ran came to its end
    assert w.count("plan", "T-2") == 1  # the plan was not paid for twice
    assert out["items"][0]["sessions"] == {"shipit": {"usd": 1, "minutes": 2}}
    w.merge("T-2")
    w.start()  # the stop file does not stop the next start
    w.until(lambda: w.pr_open("T-3"))
    assert states(w.end()) == {"T-3": "PR, no CI"}


def test_failed_and_not_clean_items_stop_once_and_the_other_items_continue(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: none)", "T-4: d (after: none)", "T-5: e (after: T-4)", "T-6: f (after: none)"], {
        "T-1": {"plan_fails": True},
        "T-2": {"result": "no result"},
        "T-3": {"result": "not clean"},
        "T-4": {"build": 0.5},
        "T-5": {},
        "T-6": {"questions": "Q-1: which one?"},
    })
    w.start()
    out = w.end()
    assert states(out) == {"T-1": "failed", "T-2": "failed", "T-3": "not clean", "T-4": "PR, no CI", "T-6": "needs you"}
    assert w.count("plan", "T-1") == w.count("build", "T-2") == w.count("build", "T-3") == w.count("plan", "T-6") == 1  # no second try in the same run
    assert (w.app / ".git" / "shipit" / "T-2" / "wave-failure.md").exists()
    w.merge("T-4")
    w.start()  # the next start does not build the not-clean item again: the skills did not change
    w.until(lambda: w.pr_open("T-5"))
    out = states(w.end())
    assert out["T-3"] == "not clean" and out["T-5"] == "PR, no CI" and w.count("build", "T-3") == 1


def correct(w, tid, cfg):
    """The owner corrects the plan of an item. Its next build ends as cfg says."""
    plan = w.tmp / "app-worktrees" / tid / "IMPLEMENTME.md"
    plan.write_text(plan.read_text().replace("## Questions", "The corrected part.\n\n## Questions"))
    (w.tmp / "cfg.json").write_text(json.dumps({**json.loads((w.tmp / "cfg.json").read_text()), tid: cfg}))


def test_a_corrected_plan_builds_the_failed_item_again(world):
    w = world(["T-1: a (after: none)"], {"T-1": {"result": "not clean"}})
    assert states(w.end(w.start())) == {"T-1": "not clean"}
    assert states(w.end(w.start())) == {"T-1": "not clean"} and w.count("build", "T-1") == 1
    correct(w, "T-1", {})
    assert states(w.end(w.start())) == {"T-1": "PR, no CI"} and w.count("build", "T-1") == 2 and w.count("plan", "T-1") == 1


def test_a_corrected_plan_builds_an_item_on_an_open_pr_again(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": code("n1"), "T-2": {**code("n2"), "result": "andon"}})
    assert states(w.end(w.start()))["T-2"] == "andon"
    assert states(w.end(w.start()))["T-2"] == "andon" and w.count("build", "T-2") == 1
    correct(w, "T-2", code("n2"))
    assert states(w.end(w.start()))["T-2"] == "planned" and w.count("build", "T-2") == 2 and w.count("plan", "T-2") == 1


def test_a_run_leaves_a_corrected_item_whose_chat_works(world, monkeypatch, tmp_path):
    w = world(["T-1: a (after: none)"], {"T-1": {"result": "not clean"}})
    w.end(w.start())
    correct(w, "T-1", {})
    (tmp_path / "chats.json").write_text('{"items": ["T-1"]}')  # shipit home: the chat of T-1 works
    monkeypatch.setenv("IRS_CHATS_FILE", str(tmp_path / "chats.json"))
    assert states(w.end(w.start())) == {"T-1": "not clean"} and w.count("build", "T-1") == 1
    (tmp_path / "chats.json").write_text('{"items": []}')
    assert states(w.end(w.start())) == {"T-1": "PR, no CI"} and w.count("build", "T-1") == 2


def test_a_chat_that_starts_during_a_run_keeps_the_waiting_corrected_item(world, monkeypatch, tmp_path):
    shared = {"result": "not clean", "touch": ["src/a.py"]}
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": shared, "T-2": shared})
    monkeypatch.setenv("IRS_CHATS_FILE", str(tmp_path / "chats.json"))
    w.end(w.start())
    correct(w, "T-1", {"build": 2})
    correct(w, "T-2", {})
    w.start()
    w.until(lambda: w.count("build", "T-1") == 2)  # T-2 waits: T-1 holds the file
    (tmp_path / "chats.json").write_text('{"items": ["T-2"]}')  # the chat of T-2 starts to work
    assert states(w.end()) == {"T-1": "PR, no CI", "T-2": "not clean"} and w.count("build", "T-2") == 1


def test_a_plan_that_is_corrected_during_a_run_waits_for_the_next_run(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {"result": "not clean"}, "T-2": {"result": "failing"}})
    w.end(w.start())
    correct(w, "T-2", {"build": 3})
    w.start()
    w.until(lambda: w.count("build", "T-2") == 2)
    correct(w, "T-1", {})
    assert states(w.end()) == {"T-1": "not clean", "T-2": "PR, no CI"} and w.count("build", "T-1") == 1
    assert states(w.end(w.start()))["T-1"] == "PR, no CI" and w.count("build", "T-1") == 2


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
    stop = json.loads(out)["stop"]
    assert "A wave already runs" in stop and "one of its sessions still runs" in stop
    w.until(lambda: w.pr_open("T-1"))
    time.sleep(0.3)  # the session ends just after it opens the PR
    assert states(w.end(w.start())) == {"T-1": "PR open", "T-2": "PR open", "T-3": "held"}
    assert not (w.tmp / "app-worktrees" / "T-1").exists()
    w.merge("T-1")
    w.start()  # the owner runs /irs:shipit after the merge
    w.until(lambda: w.pr_open("T-3"))
    w.end()
    assert [w.count(kind, t) for kind in ("plan", "build") for t in ("T-1", "T-2", "T-3")] == [1] * 6


def test_shipit_merges_the_plan_pr_and_the_items_of_the_chunk_start(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {}, "T-2": {}})
    plan = w.app / "plan.md"  # as /irs:ready leaves it: main has a draft plan, and the plan PR has the ready plan
    ready = plan.read_text()
    git(w.app, "checkout", "-q", "-b", "plan-chunk-1")
    git(w.app, "push", "-q", "origin", "plan-chunk-1")
    git(w.app, "checkout", "-q", "main")
    plan.write_text(ready.replace("status: ready", "status: draft"))
    git(w.app, "commit", "-q", "-am", "draft")
    git(w.app, "push", "-q")
    git(w.app, "checkout", "-q", "plan-chunk-1")
    git(w.app, "merge", "-q", "-X", "theirs", "main", "-m", "main")  # the plan branch starts from the newest main
    plan.write_text(ready)
    git(w.app, "commit", "-q", "-am", "Plan: chunk 1 ready")
    git(w.app, "push", "-q", "origin", "plan-chunk-1")
    git(w.app, "checkout", "-q", "main")
    git(w.app, "branch", "-q", "-D", "plan-chunk-1")  # `gh pr merge --delete-branch` deletes it; the fake gh does not
    (w.tmp / "prs.json").write_text(json.dumps([{"number": 9, "url": "https://x/pull/9", "headRefName": "plan-chunk-1", "files": [{"path": "plan.md"}]}]))
    w.start()
    assert states(w.end()) == {"T-1": "PR, no CI", "T-2": "PR, no CI"}  # both started in the same run, with no merge by the owner
    assert w.gh("pr", "merge")[0][:3] == ["pr", "merge", "9"]


def test_two_items_that_add_a_migration_do_not_build_at_the_same_time(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {
        "T-1": {"touch": ["src/migrations/004_a.sql"]},
        "T-2": {"plan": 0.6, "touch": ["src/migrations/004_b.sql"]},
    })
    w.start()
    w.end()
    assert "T-2: held: edits the same files as T-1" in w.log()
    (w.owner / "src" / "migrations").mkdir()
    (w.owner / "src" / "migrations" / "004_a.sql").write_text("x")
    git(w.owner, "add", ".")
    w.merge("T-1")
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    w.end()
    assert w.count("plan", "T-2") == 2  # the new plan sees that number 004 is taken


def test_at_most_four_items_run_or_wait_for_a_merge(world):
    ids = [f"T-{n}" for n in range(1, 7)]
    w = world([f"{t}: x (after: none)" for t in ids], {t: {"touch": [f"src/{t}.py"]} for t in ids})
    w.start()
    out = states(w.end())
    assert [out[t] for t in ids] == ["PR, no CI"] * 4 + ["waiting"] * 2
    assert not w.count("plan", "T-5") and not w.count("plan", "T-6")
    w.merge("T-1")
    w.start()
    w.until(lambda: w.pr_open("T-5"))
    w.end()
    assert not w.count("plan", "T-6")
    for t in ids[1:5]:
        w.merge(t)
    w.start()
    w.until(lambda: w.pr_open("T-6"))
    w.end()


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
    assert states(w.end()) == {"T-1": "not clean", "T-2": "PR, no CI"}
    new = w.tmp / "app-worktrees" / "T-1" / "src" / "new.py"
    new.write_text("not committed")
    add_pr(w, "T-1")
    assert states(w.end(w.start()))["T-1"] == "PR open"
    assert new.read_text() == "not committed"


def test_a_pr_that_the_owner_closes_does_not_start_a_build_from_zero(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    add_pr(w, "T-1")  # from an earlier run
    w.start()
    assert states(w.end()) == {"T-1": "PR open"}
    close_prs(w)
    assert states(w.end(w.start())) == {"T-1": "PR closed"} and not w.events()


def test_a_closed_pr_of_this_run_shows_as_closed(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    w.start()
    assert states(w.end()) == {"T-1": "PR, no CI"}
    close_prs(w)
    assert states(w.end(w.start())) == {"T-1": "PR closed"} and w.count("build", "T-1") == 1


def test_a_git_command_that_hangs_pauses_the_loop_and_tells_the_owner(world):
    import shutil
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    (w.tmp / "bin" / "git").write_text(f'#!/bin/sh\nif [ "$1" = fetch ] && [ -e "$FAKE/hang" ]; then sleep 60; fi\nexec {shutil.which("git")} "$@"\n')
    (w.tmp / "bin" / "git").chmod(0o755)
    claude = w.tmp / "bin" / "claude"
    claude.write_text(claude.read_text().replace('event("end")\n', 'event("end")\nif not plan:\n    (tmp / "hang").touch()  # git hangs from the end of the build\n'))
    w.start()
    w.until(lambda: "wave: paused: git fetch" in w.log() and "asks for a password" in w.log())
    assert w.proc.poll() is None  # a pause does not end the run
    (w.tmp / "hang").unlink()
    assert states(w.end()) == {"T-1": "PR, no CI"}  # it continued by itself, then it reported


def test_a_plan_pr_with_no_local_branch_is_seen(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    (w.owner / "plan.md").write_text((w.owner / "plan.md").read_text().replace("status: ready", "status: draft"))
    git(w.owner, "commit", "-q", "-am", "draft")
    git(w.owner, "push", "-q")
    add_pr(w, "", branch="plan-chunk-1", number=9)
    w.start()
    w.end()
    assert "chunk 1: plan PR: #9" in w.log()


def code(name, text="x = 2\n"):
    """A small change with a test: the kind that can merge alone."""
    return {"write": {f"src/{name}.py": text, f"tests/test_{name}.py": f"def test_{name}(): pass\n"}, "touch": [f"src/{name}.py", f"tests/test_{name}.py"]}


def critical_list(w, text="src/worker.py  starts Claude\n"):
    (w.owner / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (w.owner / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
    (w.owner / ".github" / "shipit-critical.txt").write_text(text)
    git(w.owner, "add", ".")
    git(w.owner, "commit", "-q", "-m", "list")
    git(w.owner, "push", "-q")
    if git(w.app, "branch", "--show-current").strip() == "main":
        git(w.app, "pull", "-q")


def test_one_item_is_built_on_an_open_pr_and_its_own_pr_opens_after_the_merge(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)", "T-3: c (after: T-1)", "T-4: d (after: T-2)"], {f"T-{n}": code(f"n{n}") for n in (1, 2, 3, 4)})
    w.start()
    out = w.end()
    assert states(out) == {"T-1": "PR, no CI", "T-2": "planned", "T-3": "planned"}
    detail = {i["item"]: i["detail"] for i in out["items"]}
    assert "it is built and reviewed" in detail["T-2"] and "its plan is ready" in detail["T-3"]  # one item on each open PR
    assert w.count("build", "T-2") == 1 and not w.count("build", "T-3") and not w.count("plan", "T-4") and not w.pr_open("T-2")  # and nothing on that item
    assert states(w.end(w.start()))["T-2"] == "planned" and w.count("build", "T-2") == 1  # another run does not build it again
    w.squash("T-1")
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    w.until(lambda: w.pr_open("T-3"))
    w.end()
    assert w.count("plan", "T-2") == 1
    git(w.app, "fetch", "-q")
    assert git(w.app, "diff", "--name-only", "origin/main...origin/t-2-x").split() == ["plan.md", "src/n2.py", "tests/test_n2.py"]  # the PR shows only its own change


def test_an_item_is_planned_again_when_the_first_pr_changed_in_the_same_lines(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": code("n1"), "T-2": {**code("n2"), "write": {"src/n1.py": "x = 5\n"}, "touch": ["src/n1.py"]}})
    w.start()
    assert "it is built and reviewed" in next(i["detail"] for i in w.end()["items"] if i["item"] == "T-2")
    git(w.owner, "fetch", "-q")
    git(w.owner, "checkout", "-q", "t-1-x")  # a review comment changes the PR
    (w.owner / "src" / "n1.py").write_text("x = 3\n")
    git(w.owner, "commit", "-q", "-am", "comment")
    git(w.owner, "push", "-q")
    w.squash("T-1")
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    w.end()
    assert "T-2: planned again: the same lines" in w.log() and w.count("plan", "T-2") == 2 and w.count("build", "T-2") == 3


def test_an_item_that_is_built_on_an_open_pr_takes_a_place(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)", "T-3: c (after: none)", "T-4: d (after: none)", "T-5: e (after: none)"], {**{f"T-{n}": code(f"n{n}") for n in (1, 3, 4, 5)}, "T-2": {**code("n2"), "plan": 1.5}})
    w.start()
    assert "its plan is ready" in next(i["detail"] for i in w.end()["items"] if i["item"] == "T-2") and not w.count("build", "T-2")  # four PRs wait


def test_a_plan_made_ahead_is_made_again_when_the_pr_changed_after_it(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)", "T-3: c (after: none)"],
              {"T-1": {**code("n1"), "build": 1.5}, "T-2": {**code("n2"), "touch": ["src/n1.py", "src/n3.py"]}, "T-3": code("n3")})  # the PR of T-3 changes a file of T-2, so T-2 is only planned
    w.start()
    w.end()
    assert "T-2: planned" in w.log()
    git(w.owner, "fetch", "-q")
    git(w.owner, "checkout", "-q", "t-1-x")  # a review comment changes the PR
    (w.owner / "src" / "n1.py").write_text("x = 3\n")
    git(w.owner, "commit", "-q", "-am", "comment")
    git(w.owner, "push", "-q")
    w.squash("T-1")
    w.squash("T-3")
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    w.end()
    assert w.count("plan", "T-2") == 2


def test_a_closed_pr_never_opens_the_pr_of_the_item_that_was_built_on_it(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": code("n1"), "T-2": code("n2")})
    w.start()
    w.end()
    assert "T-2: planned" in w.log()
    close_prs(w)
    assert states(w.end(w.start()))["T-1"] == "PR closed"  # the next run knows the PR of the run before
    assert not w.pr_open("T-2")
    assert (w.tmp / "app-worktrees" / "T-2" / "IMPLEMENTME.md").exists()


def test_questions_of_a_plan_made_ahead_reach_the_owner_early(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": code("n1"), "T-2": {**code("n2"), "questions": "which colour?"}})
    w.start()
    w.until(lambda: "T-2: needs you" in w.log())
    assert w.pr_open("T-1")


def test_the_other_pr_gets_the_newest_main_and_keeps_both_checks_in_the_plan(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": code("n1"), "T-2": code("n2")})
    plan = w.app / "plan.md"
    plan.write_text(plan.read_text().replace("\n\n", "\n"))  # lines next to each other: git gives a conflict
    git(w.app, "commit", "-q", "-am", "plan")
    git(w.app, "push", "-q")
    w.start()
    w.end()
    w.squash("T-1")
    w.start()
    w.end()
    assert "updated with main" in w.log()
    assert subprocess.run(["git", "merge-base", "--is-ancestor", "main", "t-2-x"], cwd=w.tmp / "app.git").returncode == 0
    w.squash("T-2")
    assert w.main("plan.md") == "### Chunk 1: Example | status: done\n- [x] T-1: a (after: none)\n- [x] T-2: b (after: none)\n"
    assert w.main("src/n1.py") and w.main("src/n2.py")
    assert not list((w.tmp / "app-worktrees").glob("update-*"))


def test_a_code_conflict_goes_to_the_owner_and_the_branch_stays_as_it_was(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("a", "T-1\n")})
    w.start()
    w.end()
    head = git(w.tmp / "app.git", "rev-parse", "t-1-x")
    git(w.owner, "pull", "-q")
    (w.owner / "src" / "a.py").write_text("other\n")
    git(w.owner, "commit", "-q", "-am", "other")
    git(w.owner, "push", "-q")
    assert states(w.end(w.start())) == {"T-1": "PR, conflict"}
    assert w.log().count("PR, conflict") == 1 and "src/a.py" in w.log()
    assert git(w.tmp / "app.git", "rev-parse", "t-1-x") == head


def test_a_branch_in_use_on_this_mac_is_not_updated(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    w.start()
    w.end()
    assert not (w.tmp / "app-worktrees" / "T-1").exists()
    git(w.app, "checkout", "-q", "t-1-x")  # the owner tries the PR, or runs /irs:shipit <PR#>
    head = git(w.app, "rev-parse", "HEAD")
    critical_list(w)
    w.start()
    w.end()
    assert "A folder on this Mac uses its branch" in w.log()
    assert git(w.tmp / "app.git", "rev-parse", "t-1-x") == head


def test_with_auto_merge_off_shipit_only_says_what_it_would_merge(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.app / ".git" / "irs-owner-merges").touch()
    w.start()
    assert states(w.end()) == {"T-1": "PR"}
    assert "shipit would merge it" in w.log()
    assert w.pr_open("T-1") and not w.gh("pr", "merge") and len(w.gh("pr", "comment")) == 1


def test_a_hold_stops_the_merge_also_after_the_verdict_no_reason_for_the_owner(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.app / ".git" / "irs-owner-merges").touch()
    w.start()
    w.end()
    assert "shipit would merge it" in w.log()
    (w.app / ".git" / "irs-owner-merges").unlink()
    holds.save(w.app / ".git", [{"item": "T-1", "reason": "old length", "after": "", "id": 1}])
    w.start()
    out = w.end()
    assert states(out) == {"T-1": "PR open"} and not w.gh("pr", "merge") and len(w.gh("pr", "comment")) == 1
    assert "on hold: old length" in next(i["detail"] for i in out["items"] if i["item"] == "T-1")


def test_a_fork_pr_with_the_branch_name_of_a_held_item_is_not_its_pr(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.app / ".git" / "irs-owner-merges").touch()
    w.start()
    w.end()
    (w.app / ".git" / "irs-owner-merges").unlink()
    prs = json.loads((w.tmp / "prs.json").read_text())
    holds.save(w.app / ".git", [{"pr": prs[0]["number"], "item": "T-1", "reason": "old length", "after": "", "id": 1}])
    (w.tmp / "prs.json").write_text(json.dumps([{**prs[0], "number": 99, "url": "https://x/pull/99", "isCrossRepository": True}, *prs]))
    w.start()
    assert states(w.end()) == {"T-1": "PR open"} and not w.gh("pr", "merge")


def test_the_end_of_a_run_says_a_hold_also_on_a_pr_that_shipit_does_not_check(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})  # no CI: shipit does not come to the check of the hold
    holds.save(w.app / ".git", [{"item": "T-1", "reason": "old length", "after": "", "id": 1}])
    w.start()
    out = w.end()
    assert "on hold: old length" in out["items"][0]["detail"]


def test_a_hold_that_comes_a_moment_before_the_merge_stops_it(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.tmp / "hold-at-comment").touch()
    w.start()
    assert states(w.end()) == {"T-1": "PR"}
    assert "on hold: old length" in w.log() and w.pr_open("T-1") and not w.gh("pr", "merge")


def test_by_default_shipit_merges_safe_items_one_after_the_other(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)", "T-3: c (after: T-1)", "T-4: d (after: none)"],
              {"T-1": code("n1"), "T-2": code("n2"), "T-3": code("n3"), "T-4": code("worker")})
    critical_list(w)
    w.start()
    out = w.end()  # the merges of shipit start the next items in the same run
    assert states(out) == {"T-1": "merged", "T-2": "merged", "T-3": "merged", "T-4": "PR"}
    assert all(w.main(f"src/n{n}.py") for n in (1, 2, 3))
    assert w.pr_open("T-4") and "you review it: starts Claude (src/worker.py)" in w.log()
    for call in w.gh("pr", "merge"):
        assert "--squash" in call and "--match-head-commit" in call and "--admin" not in call and "--auto" not in call
    assert {c[2] for c in w.gh("pr", "merge")} == {"1", "2", "3"}
    assert "merged by shipit" in next(i["detail"] for i in out["items"] if i["item"] == "T-1")


def test_shipit_merges_an_item_pr_that_is_still_a_draft_when_the_look_starts(world):
    w = world(["T-1: a (after: none)"], {"T-1": {**code("n1"), "draft": True}})  # `gh pr ready` fails the first time
    critical_list(w)
    w.start()
    assert states(w.end()) == {"T-1": "merged"}
    assert len(w.gh("pr", "ready")) == 2 and {c[2] for c in w.gh("pr", "merge")} == {"1"}


@pytest.mark.parametrize("reason, review, facts", [
    ("the reviewer asks for you: money", {"owner_review": {"needed": "yes", "reason": "money"}}, {}),
    ("the reviewer asks for you", {"owner_review": None}, {}),
    ("the code is not the code", {"head": "0" * 40}, {}),
    ("the last review is not clean", {"verdict": "findings"}, {}),
    ("not fully proven", {"proof": [{"item": "x", "kind": "test", "output": "ok"}]}, {}),
    ("comment or a review", {}, {"reviews": [{"body": "no"}]}),
    ("label owner-review", {}, {"labels": [{"name": "owner-review"}]}),
    ("the checks did not pass", {}, {"statusCheckRollup": [{"conclusion": "FAILURE"}]}),
    ("GitHub does not allow", {}, {"mergeStateStatus": "BLOCKED"}),
])
def test_one_failed_check_gives_the_pr_to_the_owner(world, reason, review, facts):
    w = world(["T-1: a (after: none)"], {"T-1": {**code("n1"), "review": review}})
    critical_list(w)
    (w.tmp / "gh.json").write_text(json.dumps(facts))
    w.start()
    w.until(lambda: "you review it" in w.log())
    assert reason in w.log() and not w.gh("pr", "merge")
    assert len([x for x in w.log().split("you review it: ")[1].split("\n")[0].split("; ")]) == 1  # this check alone stopped it


@pytest.mark.parametrize("facts", [{"mergeStateStatus": "UNKNOWN"}, {"statusCheckRollup": []}, {"statusCheckRollup": [{"status": "IN_PROGRESS", "conclusion": ""}]}])
def test_an_answer_that_is_not_known_yet_is_never_a_yes(world, facts):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.tmp / "gh.json").write_text(json.dumps(facts))
    w.start()
    w.until(lambda: len(w.gh("pr", "view")) >= 3)
    assert not w.gh("pr", "merge")
    (w.tmp / "gh.json").unlink()
    w.until(lambda: w.gh("pr", "merge"))  # then GitHub knows it
    assert states(w.end()) == {"T-1": "merged"}


def test_a_repo_with_no_critical_list_never_merges_alone(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    git(w.owner, "rm", "-q", ".github/shipit-critical.txt")
    git(w.owner, "commit", "-q", "-m", "no list")
    git(w.owner, "push", "-q")
    w.start()
    w.until(lambda: "no critical list" in w.log())
    assert not w.gh("pr", "merge")


def test_each_merge_of_shipit_has_the_newest_main(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": code("n1"), "T-2": code("n2")})
    critical_list(w)
    (w.tmp / "gh.json").write_text(json.dumps({"mergeStateStatus": "UNKNOWN"}))
    w.start()
    w.until(lambda: {c[2] for c in w.gh("pr", "view")} == {"1", "2"})
    (w.tmp / "gh.json").write_text(json.dumps({"mergeStateStatus": "CLEAN"}))  # both can merge in the same look. A repo without the rule "up to date" says CLEAN also for an old branch
    assert states(w.end()) == {"T-1": "merged", "T-2": "merged"}
    assert (w.tmp / "merges.log").read_text() == "newest main\n" * 2


def test_code_that_changed_after_the_review_waits_for_the_owner(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.tmp / "gh.json").write_text(json.dumps({"mergeStateStatus": "UNKNOWN"}))
    w.start()
    w.until(lambda: w.gh("pr", "view"))
    git(w.owner, "fetch", "-q")
    git(w.owner, "checkout", "-q", "t-1-x")
    (w.owner / "src" / "n1.py").write_text("x = 3\n")
    git(w.owner, "commit", "-q", "-am", "by hand")
    git(w.owner, "push", "-q")
    (w.tmp / "gh.json").write_text("{}")
    w.until(lambda: "you review it" in w.log())
    assert "you review it: the code is not the code that the reviewer read\n" in w.log() and not w.gh("pr", "merge")


@pytest.mark.parametrize("review", [{"proof": ["it works"]}, {"proof": 5}, {"owner_review": "no"}])
def test_a_review_file_with_a_wrong_form_does_not_stop_the_run(world, review):
    w = world(["T-1: a (after: none)"], {"T-1": {**code("n1"), "review": review}})
    critical_list(w)
    w.start()
    assert states(w.end()) == {"T-1": "PR"}
    assert "you review it" in w.log() and not w.gh("pr", "merge")


def test_a_branch_that_git_refuses_to_push_is_tried_three_times(world):
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    w.start()
    w.end()
    hook = w.tmp / "app.git" / "hooks" / "update"
    hook.write_text('#!/bin/sh\ncase "$1" in *t-1-x) echo x >> "$FAKE/pushes"; exit 1;; esac\n')
    hook.chmod(0o755)
    critical_list(w)
    assert states(w.end(w.start())) == {"T-1": "PR, conflict"}
    assert "cannot update the branch" in w.log()
    assert len((w.tmp / "pushes").read_text().splitlines()) == 3


def test_a_new_plan_keeps_the_answers_of_the_owner(world):
    """T-2 is planned on the PR of T-1 and has a question. The owner answers it. Then the PR of T-1 changes a file that the plan of T-2 names."""
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)", "T-3: c (after: none)"],
              {"T-1": code("n1"), "T-2": {**code("n2"), "touch": ["src/n1.py", "src/n3.py"], "questions": "which colour?"}, "T-3": code("n3")})  # the PR of T-3 changes a file of T-2, so T-2 is not built on the PR of T-1
    w.start()
    assert states(w.end())["T-2"] == "needs you"
    plan = w.tmp / "app-worktrees" / "T-2" / "IMPLEMENTME.md"
    plan.write_text("# T-2\nissue: none\n\n## Approach\n- Owner answer: blue\n\n## Files\n- touch: `src/n1.py` (edit): x\n- touch: `src/n3.py` (edit): x\n\n## Questions\n- none\n")
    assert states(w.end(w.start()))["T-2"] == "planned"
    git(w.owner, "fetch", "-q")
    git(w.owner, "checkout", "-q", "t-1-x")
    (w.owner / "src" / "n1.py").write_text("x = 3\n")
    git(w.owner, "commit", "-q", "-am", "comment")
    git(w.owner, "push", "-q")
    git(w.owner, "checkout", "-q", "main")
    w.squash("T-1")
    w.squash("T-3")
    w.start()
    w.until(lambda: w.count("plan", "T-2", "end") == 2)
    assert "Owner answer: blue" in (w.app / ".git" / "shipit" / "T-2" / "IMPLEMENTME.before.md").read_text()
    (w.app / ".git" / "shipit" / "wave-stop").touch()
    w.end()


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS sleep")
def test_the_mac_stays_awake_for_each_session_and_not_for_the_owner(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    pids = w.sessions()
    w.end()
    calls = (w.tmp / "awake.log").read_text().splitlines()
    assert sorted(calls) == sorted([f"-i -s -w {p}" for p in pids] + ["-i -s -t 900"] * 2)  # the planning and the build session


def test_another_pr_of_only_plan_text_merges_and_a_pr_with_code_waits(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    for name, path in (("docs-notes", "docs/notes.md"), ("owner-code", "src/x.py")):
        git(w.app, "checkout", "-q", "-b", name)
        (w.app / path).parent.mkdir(parents=True, exist_ok=True)
        (w.app / path).write_text("x\n")
        git(w.app, "add", ".")
        git(w.app, "commit", "-qm", name)
        git(w.app, "push", "-q", "origin", name)
        git(w.app, "checkout", "-q", "main")
    (w.tmp / "prs.json").write_text(json.dumps([
        {"number": 21, "url": "https://x/pull/21", "headRefName": "docs-notes", "files": [{"path": "docs/notes.md"}]},
        {"number": 22, "url": "https://x/pull/22", "headRefName": "owner-code", "files": [{"path": "src/x.py"}]},
    ]))
    w.start()
    w.end()
    assert any(c[2] == "21" for c in w.gh("pr", "merge")) and w.pr_open("T-1")
    assert not any(c[2] == "22" for c in w.gh("pr", "merge"))


def test_the_owner_needs_no_message_to_get_the_report_of_a_pr_that_waits(world):
    """The run ends when each PR waits for the owner, also with held, planned and waiting items. The owner merges, then starts the next run."""
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)", "T-3: c (after: none)", "T-4: d (after: none)", "T-5: e (after: none)", "T-6: f (after: none)", "T-7: g (after: none)"],
              {"T-1": code("n1"), "T-2": code("n2"), "T-3": {**code("n3"), "touch": ["src/n1.py"], "plan": 0.6}, "T-4": code("n4"), "T-5": code("n5"), "T-6": code("n6"), "T-7": code("n7")})
    w.start()
    out = w.end()  # no merge, no stop file: it ends by itself
    got = states(out)
    assert got["T-1"] == "PR, no CI" and got["T-2"] == "planned" and got["T-3"] == "held"
    assert "waiting" in got.values()
    assert w.proc.returncode == 0


def test_the_run_waits_for_a_plan_made_ahead_before_it_reports(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": code("n1"), "T-2": {**code("n2"), "plan": 1.5}})
    w.start()
    out = w.end()
    assert states(out) == {"T-1": "PR, no CI", "T-2": "planned"}
    assert w.at("plan", "T-2", "end") > w.at("build", "T-1", "end")  # the planning session ended after the PR, and the run waited for it


def test_a_plan_is_made_again_when_its_line_in_plan_md_changed(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {"touch": ["src/a.py"]}, "T-2": {"plan": 0.6, "touch": ["src/a.py"]}})
    w.start()
    assert states(w.end())["T-2"] == "held"
    git(w.owner, "pull", "-q")  # the owner changes what T-2 must do
    (w.owner / "plan.md").write_text((w.owner / "plan.md").read_text().replace("T-2: b (after: none)", "T-2: b, now with c (after: none)"))
    git(w.owner, "commit", "-q", "-am", "plan")
    git(w.owner, "push", "-q")
    w.merge("T-1")
    w.start()
    w.until(lambda: w.pr_open("T-2"))
    w.end()
    assert w.count("plan", "T-2") == 2 and w.count("build", "T-2") == 1




def test_a_saved_pr_of_another_plan_does_not_stop_an_item(world):
    """Another plan can build an item with the same number in this repo. Its saved PR is not the PR of this item."""
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    run_dir = w.app / ".git" / "shipit" / "T-1"
    run_dir.mkdir(parents=True)
    (run_dir / "pr").write_text(json.dumps({"plan": "me/other", "pr": "7"}))
    w.start()
    assert states(w.end()) == {"T-1": "PR, no CI"}


def test_a_pr_state_that_gh_cannot_read_never_builds_the_item_again(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    w.start()
    assert states(w.end()) == {"T-1": "PR, no CI"}
    close_prs(w)
    (w.tmp / "gh-fails").touch()  # gh pr view fails: the state of the PR is not known
    start = w.start()
    w.until(lambda: len(w.gh("pr", "view")) >= 2)
    (w.tmp / "gh-fails").unlink()
    assert states(w.end(start)) == {"T-1": "PR closed"} and w.count("build", "T-1") == 1
