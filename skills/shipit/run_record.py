"""The files of one item build in its run dir: state.json (what is done), result.json (how it ended) and the JSON of each agent."""

import hashlib
import json
import re

from implementme_md import questions_none

# How a build can end. result.json has one of these in `state`.
PR = "pr"  # the last review is clean and the PR is open. In comment mode: pushed and answered
NOT_CLEAN = "not clean"  # findings after the last review, or the reviewer changed the repo
ANDON = "andon"  # an agent asks the owner a question
FAILING = "failing"  # the implementer could not finish the item
FAILED = "failed"  # a command or a session failed. The next start continues at the step that failed
PAUSED = "paused"  # the owner stopped it. The next start continues
STOPPED = "stopped"  # a condition for the start was not met. Nothing ran
BUILT = "built"  # it is built on an open PR, and its review is clean. Its own PR opens after the merge of that PR
OUTDATED = "outdated"  # the PR that it was built on changed too much before its merge. wave.py plans the item again
SETTLED = (NOT_CLEAN, ANDON, FAILING)  # only the owner can continue: a start of the same build would end in the same way


class End(Exception):
    """The build ends here, with one of the states above."""

    def __init__(self, state, reason, **more):
        super().__init__(reason)
        self.state, self.reason, self.more = state, reason, more


def read_json(path):
    """The first JSON object in a file, or None. An agent sometimes writes notes after its JSON."""
    try:
        data = json.JSONDecoder().raw_decode(path.read_text().lstrip())[0]
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_json(path, data):
    """Write the full file or nothing: a killed run never leaves half a file."""
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, indent=1))
    part.replace(path)


class State(dict):
    """state.json as a dict. save() writes it."""

    def __init__(self, path):
        super().__init__(read_json(path) or {})
        self.path = path

    def save(self, **more):
        self.update(more)
        write_json(self.path, self)


def result(run_dir):
    """How the last build in this run dir ended, or {}: none ran, it runs now, or it was killed."""
    return read_json(run_dir / "result.json") or {}


def can_continue(run_dir):
    """True when a build started here and did not come to an end that only the owner can change."""
    return (run_dir / "state.json").exists() and result(run_dir).get("state") not in (PR, *SETTLED)


def plan_hash(text):
    """The hash of an IMPLEMENTME.md: another plan is another build. The `issue:` line does not count: the build writes it."""
    return hashlib.sha256(re.sub(r"(?m)^issue: .*$", "", text).encode()).hexdigest()


def corrected(run_dir, wt):
    """The hash of the plan in wt when the owner can build it again, else "". The build in run_dir ended in SETTLED, and the plan
    is another one than the plan of that build and has no open question."""
    plan, state = wt / "IMPLEMENTME.md", read_json(run_dir / "state.json")
    if result(run_dir).get("state") not in SETTLED or not state or not plan.exists():
        return ""
    old = [state.get("settled")]
    if not old[0]:  # a build from before `settled`: its copy of the plan has the `issue:` line that the build put in
        copy = run_dir / "IMPLEMENTME.md"
        old = [state.get("plan"), plan_hash(copy.read_text()) if copy.exists() else None]
    text = plan.read_text()
    now = plan_hash(text)
    return now if now not in old and questions_none(text) else ""


def archive(run_dir):
    """Move the files of an earlier build into `run-<k>/`, so a new build starts with an empty run dir. The files of wave.py stay."""
    names = ["state.json", "result.json", "report.md", "cost.txt", "pr-body.md", "learn.md"]
    old = [p for p in run_dir.iterdir() if p.is_file() and (p.name in names or p.name.startswith(("impl-", "review-", "session-", "findings-", "proof-", "security-")))]
    if old:
        folder = run_dir / f"run-{len(list(run_dir.glob('run-*'))) + 1}"
        folder.mkdir()
        for p in old:
            p.rename(folder / p.name)
