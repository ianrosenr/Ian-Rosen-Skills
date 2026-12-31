"""Writes the body of a PR: the summary, the real run, what to know before the merge, and the issue. Pure text: no git and no network.

`full` is the check of each Done-when item. It goes in a local file (stored_check.py), not in the PR.
"""

import re
from pathlib import Path

FALLBACK = "Not proven: the reviewer gave no proof."  # in the stored full check
PROOF, BEFORE = "Proof", "Before you merge"
REAL, NOT_REAL = "## Proof: a real run", "## Proof: no real run"
NO_REASON = "No real run: the reviewer gave no reason."
NO_NOTE = "- The reviewer gave no note. Look in the diff for migrations and deletions."
DOCS_NOTE = "- Only documentation changed."
STAND_INS = (NO_NOTE, DOCS_NOTE)  # they say that there is no line, so a real line replaces them
TESTS = re.compile(r"\b(pytest|unittest|vitest|jest|(npm|pnpm|yarn) (run )?test)\b")
ONLY_DOCS = "Only documentation changed, so there is nothing to run."
# Tokens with a fixed form. The reviewer keeps other secrets and personal data out: a pattern cannot find those.
SECRET = re.compile(
    r"gh[pousr]_\w{20,}|github_pat_\w{20,}|glpat-[\w-]{15,}|sk-[\w-]{20,}|xox[abprs]-[\w-]{10,}|A(?:KIA|SIA)[A-Z0-9]{16}|AIza[\w-]{30,}"
    r"|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+|(?<=Bearer )[\w.~+/=-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S)
ORDER = ("run", "test", "none")  # the strongest proof first. An entry with a screenshot comes before them


def clean(text):
    """The text with each token that has a known form replaced."""
    return SECRET.sub("<removed>", str(text or ""))


def fence(text):
    """A code block that the text cannot close."""
    ticks = "`" * max(3, *(len(x) + 1 for x in re.findall(r"`+", text)), 3)
    return f"{ticks}\n{text}\n{ticks}"


def proof_entry(p, images):
    """One proof. images: False when GitHub did not take the screenshots."""
    kind = p.get("kind") if p.get("kind") in ORDER else "none"
    lines = [f"### {clean(p.get('item'))}"]
    if kind == "none":
        yours = ["You can run it on the branch of this PR:", fence(clean(p["command"]))] if p.get("command") else []
        return "\n\n".join([*lines, f"Not proven: {clean(p.get('why')) or 'the reviewer gave no reason'}", *yours])
    if kind == "test":
        lines.append(f"Only a test: {clean(p.get('why')) or 'the reviewer gave no reason'}")
    if p.get("did"):
        lines.append(clean(p["did"]))
    if p.get("screenshot"):
        name = str(p["screenshot"]).rsplit("/", 1)[-1]
        lines.append(f"![{clean(p.get('item'))}](./{name})" if images else "Screenshot not uploaded.")
    elif p.get("why"):
        lines.append(f"No picture: {clean(p['why'])}")
    command = f"$ {clean(p['command'])}\n" if p.get("command") else ""
    lines.append(fence(f"{command}{clean(p.get('output'))}".rstrip()))
    return "\n\n".join(lines)


def full(review, code, images=True):
    """The check of each Done-when item. code: the PR changes more than documentation."""
    if not code:
        return f"## Proof\n{ONLY_DOCS}"
    entries = [p for p in review.get("proof") or [] if isinstance(p, dict) and p.get("kind") != "docs"]
    entries.sort(key=lambda p: (not p.get("screenshot"), ORDER.index(p["kind"]) if p.get("kind") in ORDER else len(ORDER)))
    return "\n\n".join(["## Proof", *(proof_entry(p, images) for p in entries)]) if entries else f"## Proof\n{FALLBACK}"


def flat(value):
    """The text of an agent as one line, so it can make no heading and no code block."""
    return " ".join(clean(value).split())


def entries(review):
    return [p for p in review.get("proof") or [] if isinstance(p, dict) and p.get("kind") != "docs"]


def real(review):
    """The `real_run` of the reviewer, or {}."""
    found = review.get("real_run")
    return found if isinstance(found, dict) else {}


def picture(review):
    """The one picture of the PR: that of the real run, or else the first one of the full check."""
    return real(review).get("screenshot") or next((p["screenshot"] for p in entries(review) if p.get("screenshot")), None)


def before(review):
    """The picture of the same view before the change, or None. It counts only beside the picture of the result, and with another file name."""
    old, shot = real(review).get("before"), picture(review)
    return old if old and shot and isinstance(old, str) and old.rsplit("/", 1)[-1] != str(shot).rsplit("/", 1)[-1] else None


def screenshots(review):
    """The files that go up with the text of the PR: the picture before the change, when there is one, then the one picture of the result."""
    return [str(p) for p in (before(review), picture(review)) if p]


def real_run(review, images):
    """(the heading, the text) of the short proof."""
    run, shot = real(review), picture(review)
    command, output = str(run.get("command") or "").strip(), str(run.get("output") or "").strip()
    steps = [x for x in run.get("steps") or [] if isinstance(x, dict) and flat(x.get("step")) and flat(x.get("result"))]
    only_test = bool(command and not steps and TESTS.search(command))
    ran = not run.get("none") and not only_test and bool(steps or (command and output))
    did = flat(run.get("did"))
    if ran:
        out = [did]
        if steps:
            cell = lambda value: flat(value).replace("|", "\\|")
            out.append("\n".join(["| Step | Result |", "|---|---|", *(f"| {cell(x.get('step'))} | {cell(x.get('result'))} |" for x in steps)]))
        if command and output:
            out.append(fence(f"$ {clean(command)}\n{clean(output)}"))
        if run.get("example"):
            out.append("One real output:\n\n" + "\n".join(f"> {x}".rstrip() for x in clean(run["example"]).strip().split("\n")))
    else:
        why = flat(run.get("none")) or ("the reviewer gave only a test." if only_test else "")
        out = [f"No real run: {why}" if why else NO_REASON, f"Checked instead: {did}" if did else ""]
    if shot:
        if images and (old := before(review)):
            out.append(f"#### Before the change\n\n![Before the change](./{old.rsplit('/', 1)[-1]})\n\n#### After the change")  # `####`: pr_proof.py counts no heading as text of the run
        out.append(f"![The real run](./{str(shot).rsplit('/', 1)[-1]})" if images else "Screenshot not uploaded.")
    elif run.get("why"):
        out.append(f"No picture: {flat(run['why'])}")
    return REAL if ran else NOT_REAL, "\n\n".join(x for x in out if x)


def before_lines(review, code):
    """The lines of `## Before you merge`. The script adds one line for each result that nobody proved."""
    notes = review.get("before_you_merge")
    lines = [f"- {flat(x)}" for x in (notes if isinstance(notes, list) else []) if flat(x)]
    for p in entries(review) if code else []:
        if p.get("kind") not in ("run", "test"):
            item = flat(p.get("item"))
            lines.append(f"- Not proven: {item if len(item) <= 80 else item[:77] + '...'}: {flat(p.get('why')) or 'the reviewer gave no reason'}")
    return lines or [NO_NOTE if code else DOCS_NOTE]


def proof(review, code, images=True):
    """The sections `## Proof: ...` and `## Before you merge`."""
    heading, text = real_run(review, images) if code else (NOT_REAL, ONLY_DOCS)
    return "\n".join([heading, text, "", f"## {BEFORE}", *before_lines(review, code)]).replace(str(Path.home()), "~")


def body(summary, proof_text, issue, marker="", learn=""):
    """marker: the sentence that wave.py looks for when plan.md is in another repo."""
    return "\n\n".join(x for x in (f"## Summary\n{clean(summary)}", proof_text, f"Closes #{issue}", marker, clean(learn).strip()) if x) + "\n"


def marked(text):
    """Each line of the text of a PR with what it is: "text", "code", or the "fence" that opens or closes a code block."""
    block = ""
    for line in text.replace("\r\n", "\n").split("\n"):
        ticks = re.match(r"\s*(`{3,})[^`]*$", line)
        if ticks and not block:
            block = ticks.group(1)
            yield line, "fence"
        elif ticks and line.strip().startswith(block) and not line.strip().strip("`"):
            block = ""
            yield line, "fence"
        else:
            yield line, "code" if block else "text"


def ends_proof(line):
    return re.match(r"## |Closes #\d|plan\.md is in ", line)


def is_heading(line, name):
    line = line.strip()
    return line == f"## {name}" or (name == PROOF and line.startswith("## Proof:"))


def part(text, name):
    """(the lines before the heading, the lines from the next section, the text of the section, the heading), or None.

    A heading inside a code block does not count.
    """
    lines, start, end = [], None, None
    for n, (line, kind) in enumerate(marked(text)):
        lines.append(line)
        if kind != "text" or end is not None:
            continue
        if start is None and is_heading(line, name):
            start = n
        elif start is not None and (ends_proof(line) if name in (PROOF, BEFORE) else line.startswith("## ")):
            end = n
    if start is None:
        return None
    end = len(lines) if end is None else end
    return lines[:start], lines[end:], "\n".join(lines[start + 1:end]).strip(), lines[start].strip()


def replace_proof(text, new):
    """The body with a new proof. No earlier line of `## Before you merge` is lost, and no other section changes.

    new: the two sections that `proof` gives.
    """
    found, notes = part(new, PROOF), part(new, BEFORE)
    old = part(text, BEFORE)
    kept = old[2].split("\n") if old else []  # as it is: a table or a code block needs its empty lines
    if old:
        text = "\n".join([*old[0], *old[1]])
    lines = kept + [x for x in (notes[2].split("\n") if notes else []) if x.strip() and x not in kept]
    if lines:  # a stand-in stays only when there is no real line, and "only documentation" only when the proof says so too
        stand_in = DOCS_NOTE if found[2].startswith(ONLY_DOCS) else NO_NOTE
        real_lines = "\n".join(x for x in lines if x not in STAND_INS).strip("\n")
        lines = [real_lines or stand_in]
    block = [found[3], found[2]] + (["", f"## {BEFORE}", *lines] if lines else [])
    old = part(text, PROOF)
    if not old:
        return "\n".join([text.rstrip(), "", *block]).lstrip("\n") + "\n"
    return "\n".join([*old[0], *block, "", *old[1]]).rstrip() + "\n"
