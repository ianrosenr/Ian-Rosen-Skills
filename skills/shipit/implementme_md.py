"""Reads IMPLEMENTME.md: the files that the item changes, and its questions."""

import re
from pathlib import Path

# A touch line, also one that a planning session wrote in another form (`- **Touch:** ...`). Group 1: the text after it.
TOUCH = re.compile(r"(?im)^\s*[-*]\s+\**touch\b\**\s*:?\**(.*)$")
PATHS = re.compile(r"\s*((?:\**`[^`]+`\**(?:, | and )?)+)")  # the file names at the start of that text
NOT_COMPARED = {"plan.md", "IMPLEMENTME.md"}


def compared(files):
    """The files that count in an overlap check. A README does not count: a conflict there is text, quick to fix.
    A file in a `migrations` folder also counts as the folder: two items that each add number 004 give a wrong chain."""
    names = {f for f in files if f not in NOT_COMPARED and Path(f).name != "README.md"}
    return names | {f.split("migrations/")[0] + "migrations/" for f in names if "migrations" in Path(f).parts[:-1]}


def touch_files(implementme):
    """The files that two items must not both change at the same time."""
    named = (PATHS.match(rest) for rest in TOUCH.findall(implementme))
    return compared(f for m in named if m for f in re.findall(r"`([^`]+)`", m.group(1)))  # a line can name several files


def bad_touch(implementme):
    """What is wrong with the touch lines, or None. A plan with no readable file is never "no files": two items could then change the same file."""
    lines = [m for m in TOUCH.finditer(implementme)]
    if not lines:
        return "it has no line `- touch: `<path>``"
    for m in lines:
        named = PATHS.match(m.group(1))
        # `src/a.py`, src/b.py -> the second name has no backticks, so it would be lost
        if not named or re.match(r"(\S*/\S|\S+\.\w)", m.group(1)[named.end():].lstrip(", ")):
            return f"this line does not have each path in backticks: {m.group(0).strip()[:150]}"
    return None


def questions(implementme):
    """The text of the Questions section."""
    part = implementme.split("## Questions", 1)
    return part[1].split("\n## ", 1)[0].strip() if len(part) == 2 else "(no Questions section)"


def questions_none(implementme):
    return re.fullmatch(r"(- )?none\.?", questions(implementme), re.I) is not None
