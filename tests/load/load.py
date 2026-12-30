#!/usr/bin/env python3
"""The load test: 1, 3 and 6 worktrees run the same list of test commands at the same time.

Run: uv run -q --with pytest --with pytest-xdist python tests/load/load.py [repeats] [worktrees ...]
"3 6" runs only the cases with 6 worktrees, three times (about 1 minute). All cases need about 2 minutes, one after the other: they measure how much worktrees slow each other down.
It makes a small repo with made-up tests, in a temporary folder. "equal": each worktree has the same content. "different": each has its own change.
It prints the time until the last worktree is done, and the spread of the repeats: (longest - shortest) / median. A spread above 10% -> exit code 1.
"CPU" is the CPU time of the tests. The same CPU with a wide spread -> other programs of the Mac made the difference.
Nothing else must use much CPU at that time: other work changes the numbers."""
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

SCENARIOS = [(1, "equal"), (3, "equal"), (3, "different"), (6, "equal"), (6, "different")]
FILES, WORKERS, LIMIT = 16, 4, 0.10
COMMANDS = [["test_part_0.py"], ["test_part_1.py", "test_part_2.py"], [], []]  # an agent runs the tests of its change, then the full suite two times
# as the real suite of this repo: two thirds of the time is CPU, and half of that is the start of processes. The rest is waiting
PART = '''import hashlib, subprocess, sys, time
from value import VALUE

def test_cpu():
    data = str(VALUE).encode()
    for _ in range(500_000):
        data = hashlib.sha256(data).digest()
    assert len(data) == 32

def test_processes():
    for _ in range(10):
        subprocess.run([sys.executable, "-I", "-S", "-c", "pass"], check=True)

def test_wait():
    time.sleep(0.25)
'''


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=load", "-c", "user.email=load@example.com", *args], cwd=cwd, check=True, capture_output=True)


def make(root, count):
    """A repo with `count` worktrees. Return their folders."""
    repo = root / "repo"
    repo.mkdir()
    (repo / "value.py").write_text("VALUE = 0\n")
    (repo / "conftest.py").write_text("")
    for i in range(FILES):
        (repo / f"test_part_{i}.py").write_text(PART)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "one")
    trees = [root / f"tree-{i}" for i in range(count)]
    for tree in trees:
        git(repo, "worktree", "add", "-q", "--detach", str(tree))
    return trees


def work(tree, failed):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    for files in COMMANDS:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-n", str(WORKERS), *files], cwd=tree, env=env, capture_output=True, text=True)
        if r.returncode:
            failed.append(r.stdout[-500:] + r.stderr[-500:])


def scenario(trees, content):
    """The seconds until the last worktree is done, and the CPU seconds of the tests."""
    for i, tree in enumerate(trees):
        (tree / "value.py").write_text(f"VALUE = {i if content == 'different' else 0}\n")
    failed = []
    threads = [threading.Thread(target=work, args=(tree, failed)) for tree in trees]
    before, start = os.times(), time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed:
        raise SystemExit(f"a made-up test failed:\n{failed[0]}")
    seconds, after = time.monotonic() - start, os.times()
    return seconds, after.children_user + after.children_system - before.children_user - before.children_system


def main(repeats=3, *counts):
    times = {s: [] for s in SCENARIOS if not counts or s[0] in counts}
    with tempfile.TemporaryDirectory() as d:
        trees = make(Path(d), max(n for n, _ in times))
        scenario(trees[:1], "equal")  # the first run fills the caches of the disk, so it does not count
        for _ in range(repeats):  # each round runs each scenario: slow drift of the Mac then touches all of them
            for n, content in times:
                times[n, content].append(scenario(trees[:n], content))
    print("| worktrees | content | seconds of each repeat | median | spread | CPU of each repeat |\n|---|---|---|---|---|---|")
    wide = False
    for (n, content), runs in times.items():
        got, cpu = zip(*runs)
        middle = statistics.median(got)
        spread = (max(got) - min(got)) / middle
        wide |= spread > LIMIT
        print(f"| {n} | {content} | {', '.join(f'{t:.1f}' for t in got)} | {middle:.1f} | {spread:.0%} | {', '.join(f'{c:.0f}' for c in cpu)} |")
    print(f"{os.cpu_count()} CPUs, load before the end {os.getloadavg()[0]:.1f}")
    return int(wide)


if __name__ == "__main__":
    raise SystemExit(main(*(int(a) for a in sys.argv[1:])))
