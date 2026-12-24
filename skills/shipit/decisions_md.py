"""Reads the decisions in force of an app: the table of docs/decisions.md, or the table "In force" of plan.md in an app with the old layout.

Command: python3 decisions_md.py [--plan <path of plan.md>] IMPLEMENTME.md
It pastes the rule of each decision that IMPLEMENTME.md names under `## Decisions that apply`. --plan: the plan is in another repo.
"""

import argparse
import re
import sys
from pathlib import Path

FILE = "docs/decisions.md"
ROW = re.compile(r"^\| ([^|]*) \| (D-\d+[^|]*)\| (.*) \| ([^|]*)\|\s*$")
ID = re.compile(r"(?<![\w-])D-\d+\b")
NAMED = re.compile(r"- (D-\d+)\b")  # a line of the section `Decisions that apply`


def table(decisions, plan):
    """The text that has the rows. decisions, plan: the text of the two files, empty when there is none."""
    return decisions if decisions.strip() else plan.split("### In force", 1)[-1].split("\n## ", 1)[0] if "### In force" in plan else ""


def rows(text):
    """{D-n: {area, rule, links}}. One row can hold several decisions."""
    found = (ROW.match(line) for line in text.splitlines())
    return {d: {"area": m[1].strip(), "rule": m[3].strip(), "links": m[4].strip()} for m in found if m for d in ID.findall(m[2])}


def paste(implementme, known):
    """IMPLEMENTME.md with the rule of today below each `- D-n: <why>` line. Each run replaces the rules that an earlier run pasted."""
    head, mark, rest = implementme.partition("\n## Decisions that apply\n")
    section, end, tail = rest.partition("\n## ")
    out, skip = [], False
    for line in section.split("\n"):
        if skip and line.startswith("  > "):
            continue
        out.append(line)
        m = NAMED.match(line)
        skip = bool(m and m[1] in known)
        if skip:
            out.append(f"  > {known[m[1]]['rule']}")
    return head + mark + "\n".join(out) + end + tail


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", type=Path, default=Path("plan.md"))
    p.add_argument("implementme", type=Path)
    a = p.parse_args()
    read = lambda f: f.read_text() if f.exists() else ""  # noqa: E731
    known = rows(table(read(a.plan.parent / FILE), read(a.plan)))
    old = a.implementme.read_text()
    a.implementme.write_text(paste(old, known))
    named = NAMED.findall(old.partition("\n## Decisions that apply\n")[2].partition("\n## ")[0])
    if missing := [d for d in named if d not in known]:
        sys.exit(f"not in force: {', '.join(missing)}. Correct these lines of {a.implementme}")
    print(f"{len(named)} rules pasted")


if __name__ == "__main__":
    main()
