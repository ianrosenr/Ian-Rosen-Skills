"""Writes the body of a PR: the summary, the proof and the issue. Pure text: no git and no network."""

import re

FALLBACK = "Not proven: the reviewer gave no proof."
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
    elif kind == "run" and p.get("why"):
        lines.append(f"No picture: {clean(p['why'])}")
    command = f"$ {clean(p['command'])}\n" if p.get("command") else ""
    lines.append(fence(f"{command}{clean(p.get('output'))}".rstrip()))
    return "\n\n".join(lines)


def proof(review, code, images=True):
    """The Proof section. code: the PR changes more than documentation."""
    if not code:
        return f"## Proof\n{ONLY_DOCS}"
    entries = [p for p in review.get("proof") or [] if isinstance(p, dict) and p.get("kind") != "docs"]
    entries.sort(key=lambda p: (not p.get("screenshot"), ORDER.index(p["kind"]) if p.get("kind") in ORDER else len(ORDER)))
    return "\n\n".join(["## Proof", *(proof_entry(p, images) for p in entries)]) if entries else f"## Proof\n{FALLBACK}"


def screenshots(review):
    return [str(p["screenshot"]) for p in review.get("proof") or [] if isinstance(p, dict) and p.get("screenshot")]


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


def replace_proof(text, new):
    """The body with a new Proof section. Nothing else changes. A heading inside a code block does not end the section."""
    out, inside, done = [], False, False
    for line, kind in marked(text):
        if kind == "text" and line.strip() == "## Proof" and not done:
            inside = done = True
            out += [new, ""]
        elif kind == "text" and inside and ends_proof(line):
            inside = False
        if not inside:
            out.append(line)
    return "\n".join(out) if done else f"{text.rstrip()}\n\n{new}\n"
