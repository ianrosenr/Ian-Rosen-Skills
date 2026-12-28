"""Writes the text of the PR of a work chat: what changes, why, which reviews ran, and the proof. Pure text: no git and no network.

A security finding never goes in this text: other people can read a PR.
"""

import re
from pathlib import Path

import pr_body
import work_md

WHAT, WHY, REVIEWS, PROOF = "What changes", "Why", "Reviews", "Proof"


def reviews(answers, security):
    """The lines that say which reviews ran. answers: the answer of each review, in order. security: the answer of the security review."""
    out = []
    for k, d in enumerate(answers, 1):
        found = [f for f in d.get("findings") or [] if not str(f.get("id")).startswith("S-")]
        out.append(f"- Review {k}{' (after a correction)' if k > 1 else ''}: {'it found defects' if found else 'clean'}")
    if security.get("skipped"):
        return [*out, "- Security review: not needed, because only documents, tests, lock files or generated files changed"]
    return [*out, f"- Security review: done, and no finding is open{'. The change was too large to give all of it to the agent at once' if security.get('partly') else ''}"]


def clean(text):
    """The text with no token and no private path of this Mac."""
    return pr_body.clean(text).replace(str(Path.home()), "~")


def new(spec, summary, lines, proof):
    """The text of a new PR."""
    return clean("\n\n".join([f"## {WHAT}\n{summary}", f"## {WHY}\n{work_md.section(spec, 'Why')}", f"## {REVIEWS}\nSeparate agents read this change before the push.\n" + "\n".join(lines), proof])) + "\n"


def add(text, spec, summary, lines, proof):
    """The text of an open PR with one more change in it. What was there stays."""
    name = work_md.title(spec)
    text = add_to(text.replace("\r\n", "\n"), WHAT, clean(f"**Later change: {name}.** {summary}"))
    text = add_to(text, REVIEWS, clean(f"Later change: {name}\n" + "\n".join(lines)))
    results = clean(proof).split("\n", 1)[1].strip()
    if results == pr_body.FALLBACK:  # the older proof does not cover this change
        results = f"### Later change: {clean(name)}\n{results}"
    old = part(text, PROOF)
    if old and "### " in old[2]:
        return add_to(text, PROOF, results) if "### " in results else text
    if old and "### " in results:  # it said that there was nothing to prove
        return "\n".join([*old[0], results, "", *old[1]]).rstrip() + "\n"
    return text if old else add_to(text, PROOF, results)


def part(text, name):
    """(the lines up to the heading, the lines after the section, the text of the section), or None. A heading in a code block does not count."""
    lines, block, start, end = text.split("\n"), "", None, None
    for n, line in enumerate(lines):
        ticks = re.match(r"\s*(`{3,})", line)
        if ticks and not block:
            block = ticks[1]
        elif ticks and line.strip().startswith(block) and not line.strip().strip("`"):
            block = ""
        elif not block and start is None and line.strip() == f"## {name}":
            start = n + 1
        elif not block and start is not None and line.startswith("## "):
            end = n
            break
    return None if start is None else (lines[:start], lines[end:] if end else [], "\n".join(lines[start:end]).strip())


def add_to(text, name, more):
    """Put `more` at the end of a section. No such section -> make it at the end."""
    old = part(text, name)
    if not old:
        return f"{text.rstrip()}\n\n## {name}\n{more}\n".lstrip()
    return "\n".join([*old[0], old[2], "", more, "", *old[1]]).rstrip() + "\n"
