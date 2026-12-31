"""Reads the instructions of a work chat: the short task file that its agents get. The form is in rules/modes/home-work.md."""

import re

SECTIONS = ("Goal", "Why", "Done when", "Decisions that apply", "Out of scope", "Files")


def section(text, name):
    m = re.search(rf"(?ms)^## {re.escape(name)}[ \t]*\n(.*?)(?=^## |\Z)", text)
    return m[1].strip() if m else ""


def title(text):
    m = re.match(r"# (.+)", text.strip())
    return m[1].strip() if m else ""


def results(text):
    """How many results must be true at the end."""
    return len(re.findall(r"(?m)^- \S", section(text, "Done when")))


def head(text):
    """The lines between the title and the first section."""
    return re.split(r"(?m)^## ", text, maxsplit=1)[0]


def pr(text):
    """The number of the open PR that this work corrects, or None: the PR of the chat itself."""
    m = re.search(r"(?m)^pr: *#?(\d+) *$", head(text))
    return m[1] if m else None


def merges_main(text):
    return bool(re.search(r"(?m)^merge main: *yes *$", head(text)))


def replaces(text):
    """True when this change replaces the result of each earlier build of the chat. The PR then gets its summary and its proof in place of the old ones."""
    return bool(re.search(r"(?m)^replaces: *yes *$", head(text)))


def problem(text):
    """What is wrong with the form, or None."""
    if not title(text):
        return "the first line is not `# <title>`"
    if missing := [f"## {name}" for name in SECTIONS if not section(text, name)]:
        return f"these sections are empty or missing: {', '.join(missing)}"
    if not results(text):
        return "`## Done when` has no line that starts with `- `"
    if bad := [line for line in head(text).splitlines() if re.match(r"(?i)(pr|merge main|replaces):", line) and not re.match(r"pr: *#?\d+ *$|(merge main|replaces): *yes *$", line)]:
        return f"this line does not have the fixed form: {bad[0]}"
    if replaces(text) and pr(text):
        return "`replaces: yes` is only for the PR of this chat: remove it, or remove the line `pr:`"
    return None
