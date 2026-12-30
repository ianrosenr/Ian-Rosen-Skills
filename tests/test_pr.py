"""Free tests for skills/shipit/pr.py, with a real git and a fake `gh`. Run: uv run --with pytest pytest -q tests/test_pr.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASS = [{"name": "ci", "bucket": "pass", "link": "https://ci/1"}]
# gh.json holds the PR and the checks. A merge pushes the branch as one new commit on main, as GitHub does.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
tmp = Path(os.environ["FAKE"]); a = sys.argv[1:]
d = json.loads((tmp / "gh.json").read_text())
git = lambda *w: subprocess.run(["git", "-C", str(tmp / "other"), *w], check=True, capture_output=True, text=True).stdout.strip()
with (tmp / "gh.log").open("a") as f:
    f.write(json.dumps(a) + "\n")
git("fetch", "-q", "origin")
head = lambda: git("rev-parse", "origin/work")
if a[:2] == ["pr", "checks"]:
    print(json.dumps(d["checks"]))
elif a[:2] == ["pr", "create"]:
    d["state"] = "OPEN"; print("https://github.com/me/app/pull/7")
elif a[:2] == ["pr", "list"]:
    print(d["head"] if "-q" in a else json.dumps([{"number": 7, "headRefOid": d["head"]}] if d["state"] == a[a.index("--state") + 1].upper() else []))
elif a[:2] == ["pr", "view"]:
    print(json.dumps({"number": 7, "url": "https://github.com/me/app/pull/7", "state": d["state"], "mergeable": d["mergeable"], "headRefOid": head()}))
elif a[:2] == ["pr", "merge"]:
    d["head"] = head(); assert a[-1] == d["head"]
    git("checkout", "-q", "-B", "main", "origin/main"); git("merge", "-q", "--squash", "origin/work"); git("commit", "-qm", "Work (#7)"); git("push", "-q", "origin", "main")
    d["state"] = "MERGED"
(tmp / "gh.json").write_text(json.dumps(d))
'''


def git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


class World:
    def __init__(self, tmp):
        self.tmp, self.app = tmp, tmp / "app"
        git(tmp, "init", "-q", "--bare", "-b", "main", "hub.git")
        git(tmp, "clone", "-q", "hub.git", "app")
        self.write(".github/workflows/ci.yml", "on: pull_request\n")
        git(self.app, "push", "-q", "origin", "main")
        git(self.app, "remote", "set-head", "origin", "main")
        git(tmp, "clone", "-q", "hub.git", "other")
        git(self.app, "checkout", "-q", "-b", "work")
        self.write("a.py", "x = 1\n")
        (tmp / "text.md").write_text("text\n")
        (tmp / "bin").mkdir()
        (tmp / "bin" / "gh").write_text(FAKE_GH)
        (tmp / "bin" / "gh").chmod(0o755)
        self.set()

    def set(self, **k):
        (self.tmp / "gh.json").write_text(json.dumps({"state": "NONE", "mergeable": "MERGEABLE", "checks": PASS, "head": "", **k}))

    def write(self, name, text):
        (self.app / name).parent.mkdir(parents=True, exist_ok=True)
        (self.app / name).write_text(text)
        git(self.app, "add", ".")
        git(self.app, "commit", "-qm", name)

    def pr(self, *words, cwd=None, **env):
        code = "import sys,checks,pr; checks.INTERVAL=0; pr.time.sleep=lambda s:None; pr.TIMEOUT=0; sys.exit(pr.start(sys.argv[1:]))"
        base = {k: v for k, v in os.environ.items() if k != "IRS_ROLE"}
        return subprocess.run([sys.executable, "-c", code, *words], cwd=cwd or self.app, capture_output=True, text=True,
                              env={**base, "PYTHONPATH": str(ROOT / "skills/shipit"), "FAKE": str(self.tmp), "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", **env})

    def open(self, *more, **k):
        return self.pr("open", "Work", str(self.tmp / "text.md"), *more, **k)

    def calls(self, name):
        log = self.tmp / "gh.log"
        return [a for a in map(json.loads, log.read_text().splitlines()) if a[1] == name] if log.exists() else []


@pytest.fixture
def w(tmp_path, monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "me")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "me@example.com")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    return World(tmp_path)


def test_open_waits_for_the_checks_and_leaves_the_merge_to_the_owner(w):
    r = w.open()
    assert r.returncode == 0 and r.stdout.splitlines()[-1] == "done: https://github.com/me/app/pull/7 waits for the owner", r.stdout + r.stderr
    assert len(w.calls("create")) == 1 and not w.calls("merge") and len(r.stdout.splitlines()) == 4


def test_merge_updates_main_and_keeps_the_branch_that_a_folder_uses(w):
    r = w.open("--merge")
    assert r.returncode == 0 and "merged: #7" in r.stdout and "the local branch work stays" in r.stdout, r.stdout + r.stderr
    assert git(w.app, "log", "-1", "--format=%s", "main") == "Work (#7)" and git(w.app, "branch", "--show-current") == "work"


def test_merged_after_the_owner_merged(w):
    w.open("--merge")
    r = w.pr("merged")
    assert r.returncode == 0 and r.stdout.splitlines()[-1] == "done: main is up to date"
    w.write("b.py", "y = 1\n")
    r = w.pr("merged")
    assert r.returncode == 1 and "no merged PR with the newest commit" in r.stdout


def test_an_open_pr_gets_the_new_commit(w):
    w.set(state="OPEN")
    r = w.open()
    assert r.returncode == 0 and "it was open" in r.stdout and not w.calls("create")


@pytest.mark.parametrize("state, says", [
    ({"checks": [{**PASS[0], "bucket": "fail"}]}, "checks: failed: ci https://ci/1"),
    ({"checks": []}, "checks: not done"),
    ({"mergeable": "CONFLICTING"}, "conflict with main"),
])
def test_a_problem_stops_the_merge(w, state, says):
    w.set(**state)
    r = w.open("--merge")
    assert r.returncode == 1 and r.stdout.splitlines()[-1].startswith("stopped: ") and says in r.stdout and not w.calls("merge")


def test_a_repo_with_no_checks_is_not_merged(w):
    git(w.app, "rm", "-q", "-r", ".github")
    git(w.app, "commit", "-qm", "no ci")
    r = w.open("--merge")
    assert r.returncode == 1 and "repo has no CI" in r.stdout and not w.calls("merge")


@pytest.mark.parametrize("on", [{"pr": 7}, {"branch": "work"}])
def test_a_hold_stops_the_merge_until_it_ends(w, on):
    holds = w.app / ".git" / "shipit" / "holds.json"
    holds.parent.mkdir()
    holds.write_text(json.dumps({"holds": [{**on, "reason": "old", "after": "", "id": 1}]}))
    r = w.open("--merge")
    assert r.returncode == 1 and r.stdout.splitlines()[-1] == "stopped: the PR is on hold: old" and not w.calls("merge"), r.stdout + r.stderr
    holds.write_text(json.dumps({"holds": []}))
    r = w.open("--merge")
    assert r.returncode == 0 and len(w.calls("merge")) == 1, r.stdout + r.stderr


def test_the_owner_file_stops_the_merge(w):
    (w.app / ".git" / "irs-owner-merges").touch()
    r = w.open("--merge")
    assert r.returncode == 1 and "the owner merges in this repo" in r.stdout and not w.calls("merge")


def test_it_pushes_nothing_from_main_with_open_changes_or_from_an_agent_of_shipit(w):
    assert "an agent of shipit" in w.open(IRS_ROLE="implementer").stdout
    (w.app / "a.py").write_text("x = 2\n")
    assert "have no commit" in w.open().stdout
    git(w.app, "checkout", "-q", "-f", "main")
    assert "this folder is on main" in w.open().stdout
    assert not w.calls("create") and git(w.app, "ls-remote", "origin", "work") == ""
