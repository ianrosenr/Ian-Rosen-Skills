"""The full check of each Done-when item as a file in the run folder, for the owner and for later agents. It is never in a PR."""

import json
from pathlib import Path

import pr_body

NAME = "proof-check.md"  # `proof-`: run_record.archive moves it with its run


def write(run_dir, review, code):
    """Write the file. Its pictures are in the same folder."""
    text = pr_body.clean(pr_body.full(review, code)).replace(str(Path.home()), "~")
    (run_dir / NAME).write_text(f"# The full check\n\n{text}\n")


def paths(common, number):
    """The files of the PR with this number that are still there. common: the git folder of the repo."""
    out = []
    for p in sorted((common / "shipit").rglob(NAME)):
        try:
            state = json.loads((p.parent / "state.json").read_text())
        except (OSError, ValueError):
            continue
        if str(state.get("pr")) == str(number):
            out.append(str(p))
    return out
