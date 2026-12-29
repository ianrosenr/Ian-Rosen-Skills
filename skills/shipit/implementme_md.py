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


def question_count(implementme):
    """The number of entries under Questions: the lines with no indent that start as the first one does. 0: none."""
    text = "" if questions_none(implementme) else questions(implementme)
    for mark in (r"[-*] ", r"\d+[.)] ", r"### "):
        if re.match(mark, text):
            return len(re.findall(f"(?m)^{mark}", text))
    return 1 if text else 0


def questions_none(implementme):
    return re.fullmatch(r"(- )?none\.?", questions(implementme), re.I) is not None


HEADINGS = ["Change", "Approach", "Done when", "Decisions that apply", "Project rules that apply", "Rules of the plan repo", "Files", "Tests", "Out of scope", "Questions", "Learn"]  # rules/parts/planner-form-of-implementme.md
OPTIONAL = {"Project rules that apply", "Rules of the plan repo", "Learn"}  # the first one: plans before implementme 1.31.0
APPROACH = ("rung", "shortcuts", "question tiers", "picks")


def warnings(implementme, folder):
    """What differs from rules/parts/planner-form-of-implementme.md, or from the files in the repo. A warning stops nothing: the plan can still be good."""
    out = []
    head, *parts = re.split(r"(?m)^## ", implementme)
    sections = {p.split("\n", 1)[0].strip(): p.split("\n", 1)[-1] for p in parts}
    if not re.match(r"# T-\d+: \S", head):
        out.append("line 1 is not `# T-<n>: <title>`")
    out += [f"the head has no `{name}`" for name, pattern in (("chunk:", r"(?m)^chunk:"), ("test_cmd:", r"test_cmd: *`"), ("issue:", r"(?m)^issue:"), ("> <the plan.md line>", r"(?m)^> "), ("purpose:", r"(?m)^purpose: *\S")) if not re.search(pattern, head)]
    out += [f"no section `## {h}`" for h in HEADINGS if h not in sections and h not in OPTIONAL]
    known = [h for h in sections if h in HEADINGS]
    if known != sorted(known, key=HEADINGS.index):
        out.append("the sections are not in the order of the template")
    if "Approach" in sections:
        out += [f"Approach has no `{key}:`" for key in APPROACH if not re.search(rf"(?m)^\s*- \**{key}\b", sections["Approach"])]
    if "Done when" in sections and not re.search(r"(?m)^\s*- ", sections["Done when"]):
        out.append("Done when has no item")
    for kind, names, rest in re.findall(r"(?im)^\s*[-*] \**(touch|read)\b\**\s*:?\**\s*((?:`[^`]+`(?:, | and )?)+)(.*)$", sections.get("Files", "")):
        for name in re.findall(r"`([^`]+)`", names):
            path = re.sub(r":\d+(-\d+)?$", "", name)
            new = kind.lower() == "touch" and re.match(r"\s*\(new", rest)
            if not re.fullmatch(r"[\w./@+-]+", path) or path.startswith("/"):
                continue  # a pattern, a command or a file outside the repo
            if new and (Path(folder) / path).exists():
                out.append(f"`{path}` is marked (new), but it is in the repo")
            elif not new and not (Path(folder) / path).exists():
                out.append(f"`{path}` is not in the repo")
    return out
