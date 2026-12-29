"""The files of one item build in its run dir: state.json (what is done), result.json (how it ended) and the JSON of each agent."""

import json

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


def archive(run_dir):
    """Move the files of an earlier build into `run-<k>/`, so a new build starts with an empty run dir. The files of wave.py stay."""
    names = ["state.json", "result.json", "report.md", "cost.txt", "pr-body.md", "learn.md"]
    old = [p for p in run_dir.iterdir() if p.is_file() and (p.name in names or p.name.startswith(("impl-", "review-", "session-", "findings-", "proof-", "security-")))]
    if old:
        folder = run_dir / f"run-{len(list(run_dir.glob('run-*'))) + 1}"
        folder.mkdir()
        for p in old:
            p.rename(folder / p.name)
