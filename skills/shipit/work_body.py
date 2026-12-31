"""Writes the text of the PR of a work chat: what changes, why, which reviews ran or that none ran, the real run, and what to know before the merge. Pure text: no git and no network.

A security finding never goes in this text: other people can read a PR.
"""

import re
from pathlib import Path

import pr_body
import pr_proof
import work_md

SUMMARY, OLD_SUMMARY, WHY, REVIEWS = "Summary", "What changes", "Why", "Reviews"  # OLD_SUMMARY: the name in older PRs
UNREAD = "- No reviewer read this change, and no security review ran"
READ_ALL = "- This review read all changes of the PR, also the changes that no reviewer read before"


def reviews(answers, security, after_merge=False):
    """The lines that say which reviews ran. answers: the answer of each review, in order. security: the answer of the security review.
    after_merge: the build merged main, and the security review read only what the build changed (work.py, security_base)."""
    out = []
    for k, d in enumerate(answers, 1):
        found = [f for f in d.get("findings") or [] if not str(f.get("id")).startswith("S-")]
        out.append(f"- Review {k}{' (after a correction)' if k > 1 else ''}: {'it found defects' if found else 'clean'}")
    if security.get("skipped"):
        return [*out, f"- Security review: not needed, because {'besides the merge of main, ' if after_merge else ''}only documents, tests, lock files or generated files changed"]
    return [*out, f"- Security review: done, and no finding is open{'. The change was too large to give all of it to the agent at once' if security.get('partly') else ''}"
                  f"{'. It read what this build changed, not the code that the merge of main brought' if after_merge else ''}"]


def unread(why):
    """The lines when no review ran. why: the reason of review_path, in plain words."""
    return [f"{UNREAD}. Why: {why}."]


def unread_left(text):
    """True when the PR has a change that no reviewer read, and no later review read all."""
    old = pr_body.part(text.replace("\r\n", "\n"), REVIEWS)
    said = old[2] if old else ""
    return said.rfind(UNREAD) > said.rfind(READ_ALL)


def clean(text):
    """The text with no token and no private path of this Mac."""
    return pr_body.clean(text).replace(str(Path.home()), "~")


def paragraph(text):
    """The text of an agent as one line that starts no heading and no code block. So it cannot hide the lines of `## Reviews`."""
    return re.sub(r"^(?:\s|#+(?=\s|$)|`{3,}|~{3,})+", "", " ".join(str(text).split()))


def short(text):
    """The first 3 sentences, as one paragraph."""
    return " ".join(re.split(r"(?<=[.!?])\s+", paragraph(text))[:3])


def new(spec, summary, lines, proof):
    """The text of a new PR. proof: what pr_body.proof gives."""
    who = "A script decided that this change needs no review." if lines[0].startswith(UNREAD) else "Separate agents read this change before the push."
    return clean("\n\n".join([f"## {SUMMARY}\n{paragraph(summary)}", f"## {WHY}\n{short(work_md.section(spec, 'Why'))}", f"## {REVIEWS}\n{who}\n" + "\n".join(lines), proof])) + "\n"


def add(text, spec, summary, lines, proof):
    """The text of an open PR with one more change in it. What was there stays.
    The instructions say `replaces: yes` -> the summary and the proof of this change replace the old ones. `## Reviews` keeps each line."""
    name = work_md.title(spec)
    text = text.replace("\r\n", "\n")
    old = pr_body.part(text, REVIEWS)
    if old and unread_left(text) and not lines[0].startswith(UNREAD):  # work.py starts such a review at main
        lines = [*lines, READ_ALL]
    head = OLD_SUMMARY if pr_body.part(text, OLD_SUMMARY) else SUMMARY
    if work_md.replaces(spec):
        text = put(text, head, clean(paragraph(summary)))
        text = add_to(text, REVIEWS, clean(f"Replaces the changes before it: {name}\n" + "\n".join(lines)))
        if not pr_body.part(proof, pr_body.PROOF)[2].startswith(pr_body.ONLY_DOCS):  # only documents changed: the older proof stays
            return pr_body.replace_proof(text, clean(proof))
        return pr_body.replace_proof(text, joined(pr_body.part(text, pr_body.PROOF), clean(proof), clean(name)))
    text = add_to(text, head, clean(f"**Also in this PR: {name}.** {paragraph(summary)}"))
    text = add_to(text, REVIEWS, clean(f"Also in this PR: {name}\n" + "\n".join(lines)))
    return pr_body.replace_proof(text, joined(pr_body.part(text, pr_body.PROOF), clean(proof), clean(name)))


def joined(old, proof, name):
    """The new proof with the older proof of the PR in it."""
    if not old or old[2].startswith(pr_body.ONLY_DOCS):
        return proof
    new = pr_body.part(proof, pr_body.PROOF)
    ran = pr_body.REAL in (old[3], new[3]) or (old[3] == f"## {pr_body.PROOF}" and real_use(old[2]))
    if new[2].startswith(pr_body.ONLY_DOCS):  # only documents changed: the older proof stays
        body = old[2]
    else:
        body = f"{old[2]}\n\n### Also in this PR: {name}\n\n{new[2]}"
    notes = pr_body.part(proof, pr_body.BEFORE)
    return "\n".join([pr_body.REAL if ran else pr_body.NOT_REAL, body, "", f"## {pr_body.BEFORE}", notes[2] if notes else ""])


def real_use(old):
    """True when a result of a proof in the old form shows a real use. A test is not one."""
    _, results = pr_proof.section(f"## {pr_body.PROOF}\n{old}")
    return any(pr_proof.reason(r["text"], "Only a test:") is None and pr_proof.reason(r["text"], "Not proven:") is None
               and any(x.startswith("$ ") and not pr_body.TESTS.search(x) for x in r["code"]) for r in results)


def put(text, name, new):
    """Replace the text of a section. No such section -> make it at the end."""
    old = pr_body.part(text, name)
    if not old:
        return add_to(text, name, new)
    return "\n".join([*old[0], old[3], new, "", *old[1]]).rstrip() + "\n"


def add_to(text, name, more):
    """Put `more` at the end of a section. No such section -> make it at the end."""
    old = pr_body.part(text, name)
    if not old:
        return f"{text.rstrip()}\n\n## {name}\n{more}\n".lstrip()
    return "\n".join([*old[0], old[3], old[2], "", more, "", *old[1]]).rstrip() + "\n"
