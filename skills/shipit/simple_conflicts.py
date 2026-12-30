"""Corrects the conflicts that have only one right answer, so no agent is necessary for them. conflict_pr.py calls it in a folder where the merge of main stopped.

- Main deleted CHANGELOG.md -> it stays deleted.
- The two sides of a file in OWN differ only in the number of lines `version: 1.2.3` -> the next minor version after the higher one. In another file, the number can be the version of an outside tool, and the next one possibly does not exist.
A file with one other conflict stays as it is: an agent corrects all of it.
"""

import re

from shell import run

OWN = {"SKILL.md", "contracts.json"}  # each version in them is a number that the repo gives itself
HUNK = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)
VERSION = re.compile(r"""(?m)^(\s*(?:- )?["']?version["']?\s*[:=]\s*["']?)(\d+)\.(\d+)\.(\d+)(?=["',\s]|$)""")


def one_version(m):
    """The text for a conflict of version lines, or None."""
    ours, theirs = m[1], m[2]
    pairs = list(zip(VERSION.finditer(ours), VERSION.finditer(theirs)))
    if not pairs or VERSION.sub(r"\1", ours) != VERSION.sub(r"\1", theirs):
        return None
    numbers = iter([max(tuple(map(int, v.groups()[1:])) for v in pair) for pair in pairs])

    def higher(v):
        major, minor, _ = next(numbers)
        return f"{v[1]}{major}.{minor + 1}.0"
    return VERSION.sub(higher, ours)


def versions(text):
    """The text with each conflict corrected, or None when one is not only a version."""
    parts = [one_version(m) for m in HUNK.finditer(text)]
    if not parts or None in parts:
        return None
    parts = iter(parts)
    return HUNK.sub(lambda m: next(parts), text)


def solve(folder, files):
    """{file: what was done} for each file that is corrected and added to the merge."""
    done = {}
    for f in files:
        steps = {row.split("\t")[0].split()[2] for row in run("git", "ls-files", "-u", "--", f":(top){f}", cwd=folder).splitlines()}
        name = f.rsplit("/", 1)[-1]
        if name == "CHANGELOG.md" and steps == {"1", "2"}:  # step 3 is main: it has no such file
            run("git", "rm", "-q", "-f", "--", f":(top){f}", cwd=folder)
            done[f] = "main deleted it, so it stays deleted"
        elif name in OWN and steps == {"1", "2", "3"}:
            path = folder / f
            try:
                text = versions(path.read_bytes().decode())  # bytes: each line end stays
            except UnicodeDecodeError:
                continue
            if text is not None:
                path.write_bytes(text.encode())
                run("git", "add", "--", f":(top){f}", cwd=folder)
                done[f] = "both sides raised the version, so it is the next free one"
    return done
