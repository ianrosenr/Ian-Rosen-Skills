"""The proof of a change that no reviewer reads: the question to the builder, and the check of its answer."""

from pathlib import Path

import pr_body
import pr_proof
import work_body
import work_md
from contracts import RULES
from page_files import changes_page
from review_path import FRONTEND

PICTURES = (".png", ".jpg", ".jpeg", ".gif", ".webp")
HERE = Path(__file__).resolve().parent


def question(out, path):
    """The one more prompt for the session of the builder."""
    rules = (RULES / "builder-proof.md").read_text()
    form = pr_proof.__doc__.split("proof.json has the full check", 1)[1].split("Put text.md", 1)[0]
    page = (f"The change is on a page that a person sees. Open the changed page in a real browser (`python3 {HERE / 'browser.py'}`). "
            "Put the path of its screenshot in `screenshot` of `real_run`.\n" if path == FRONTEND else "")
    return (f"Your work is committed. No reviewer reads this change, so the proof for the PR comes from you. Run each proof now at HEAD.\n"
            f"Do not change, add or commit a file of the repo. Put each picture in {out.parent}.\n{page}\n{rules}\n"
            f"The form of the JSON with the full check{form}\n"
            f"Give one `proof` entry for each result under `## Done when` of the task file.\n"
            'You see a security risk in the change -> add it to `notes` as {"text":"...","security":true}.\n'
            f"Add `proof`, `real_run` and `before_you_merge` to your JSON, and keep each other key. Save the full JSON in {out} again, and check it with `python3 -m json.tool`.")


def security_note(answer):
    notes = answer.get("notes") or []
    if not isinstance(notes, list):
        return True  # a wrong form is a doubt
    return any(isinstance(n, dict) and n.get("security") for n in notes)


def problem(data, spec, files, path, wt, summary, lines):
    """Why this answer is not a valid proof, or "". lines: the lines of `## Reviews` that the PR will have."""
    if data.get("status") != "done":
        return "the builder gave no proof"
    proof = [p for p in data.get("proof") or [] if isinstance(p, dict)]
    notes = data.get("before_you_merge")
    if len(proof) < work_md.results(spec) or all(p.get("kind") == "docs" for p in proof) or not (isinstance(notes, list) and notes):
        return "the proof of the builder is not complete"
    if pr_body.real_run(data, True)[0] != pr_body.REAL:
        return "the builder did no real run"
    pictures = pr_body.screenshots(data)
    if any(not (Path(p).is_file() and Path(p).suffix.lower() in PICTURES) for p in pictures) or (path == FRONTEND and not pictures):
        return "the proof of the builder has no screenshot"
    text = work_body.new(spec, summary, lines, pr_body.proof(data, True))
    missing = pr_proof.look(text, files, changes_page(wt, files), False)[0]
    if pr_proof.needs_proof(files):
        missing += pr_proof.entry_problems(data, files)
    return "the proof of the builder does not pass the check of the PR text" if missing else ""
