"""What a build waits for or runs now: the test lock or a test program. It reads the process table below the process of the build.

A `lockf` or `flock` process with no child waits. One with a child holds the lock. No command text leaves this file.
"""

import subprocess
from pathlib import Path

LOCKS = {"lockf": ("t",), "flock": ("w", "E")}  # the program -> the last letters of its options that take a value
TESTS = {"pytest", "py.test", "vitest", "jest", "playwright"}
TEST_WORD = {"bun", "cargo", "go", "npm", "pnpm", "yarn"}  # `<program> test` runs tests
RUN, OURS, OTHER = "Tests run", "Waits for the tests of another chat", "Waits for other tests"


def processes():
    """{pid: (parent, command)} of each process of the Mac."""
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True, errors="replace").stdout
    rows = (line.split(None, 2) for line in out.splitlines())
    return {int(r[0]): (int(r[1]), r[2]) for r in rows if len(r) == 3 and r[0].isdigit() and r[1].isdigit()}


def lock_file(command):
    """The lock file of a `lockf` or `flock` command, else None."""
    words = command.split()
    if not words or (values := LOCKS.get(Path(words[0]).name)) is None:
        return None
    rest = iter(words[1:])
    for word in rest:
        if not word.startswith("-"):
            return word
        if word.endswith(values):
            next(rest, None)
    return None


def is_test(command):
    """True for a test program. A shell or a lock that only has the name of one in its words is none."""
    words = command.split()
    if not words:
        return False
    name, rest = Path(words[0]).name.lower(), words[1:]
    if name.startswith(("python", "node")):
        for n, word in enumerate(rest):
            if word == "-m":
                return rest[n + 1:n + 2] in (["pytest"], ["unittest"])
            if not word.startswith("-"):
                name, rest = Path(word.lstrip("(")).stem.lower(), rest[n + 1:]
                break
    return name in TESTS or name in TEST_WORD and (rest[:1] == ["test"] or rest[:2] == ["run", "test"])


def of(table, pid, others):
    """RUN, OURS, OTHER or "" for the build with the process `pid`. others: the processes of the builds of the other chats."""
    children = {}
    for child, (parent, _) in table.items():
        children.setdefault(parent, []).append(child)

    def below(root):
        found = list(children.get(root, []))
        for child in found:  # the list grows while we read it
            found += children.get(child, [])
        return found

    mine = below(pid)
    if any(is_test(table[p][1]) for p in mine):
        return RUN
    waits = {lock_file(table[p][1]) for p in mine if p not in children} - {None}
    if not waits:
        return ""
    held = any(p in children and lock_file(table[p][1]) in waits for other in others for p in below(other))
    return OURS if held else OTHER
