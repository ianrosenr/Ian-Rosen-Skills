"""Starts the agents of an item build one after the other, and checks what each one gives back.

An agent that is done never runs a second time: state.json has its label, and its JSON file has the answer.
An agent that was stopped in the middle runs again. Its half-done work goes to a branch `old/...` first.
"""

import hashlib
from pathlib import Path

from run_record import FAILED, NOT_CLEAN, PAUSED, End, read_json
from sessions import claude
from shell import run
from worktrees import save_partial

HERE = Path(__file__).resolve().parent
ANSWERS = {"implementer": ("status", ("done", "andon", "failing")), "reviewer": ("verdict", ("clean", "findings", "andon"))}


def repo_state(wt):
    """HEAD, and one hash for each tracked file that differs from HEAD. Untracked files (test caches) do not count."""
    files = [f for f in run("git", "diff", "HEAD", "--name-only", "-z", cwd=wt).split("\0") if f]
    return {"HEAD": run("git", "rev-parse", "HEAD", cwd=wt), **{f: hashlib.sha256(run("git", "diff", "HEAD", "--", f":(top){f}", cwd=wt).encode()).hexdigest() for f in files}}


def answer(role, path):
    """The JSON of an agent, or None when it does not have the form that its instructions give."""
    key, allowed = ANSWERS[role]
    data = read_json(path)
    if not data or data.get(key) not in allowed:
        return None
    findings = data.get("findings") or []
    if role == "reviewer" and (not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings) or (data["verdict"] == "findings") != bool(findings) and data["verdict"] != "andon"):
        return None  # `clean` with findings, or `findings` with none
    return data


class Agents:
    def __init__(self, wt, run_dir, state, stopping, say):
        """stopping(): True when no new agent must start. say(text): tells the owner about a step."""
        self.wt, self.run_dir, self.state, self.stopping, self.say = wt, run_dir, state, stopping, say
        for key, empty in (("agents", {}), ("sessions", []), ("events", []), ("old_branches", [])):
            state.setdefault(key, empty)

    def note(self, text):
        """An event for the report: something that is not the normal way."""
        self.state["events"].append(text)
        self.state.save()

    def run(self, role, label, inputs):
        """Run one agent, or give back the answer that it gave before. `label` names its files, for example impl-1."""
        out, seen = self.run_dir / f"{label}.json", self.state["agents"].get(label, {})
        if seen.get("done") and (data := answer(role, out)):
            return data
        if seen:
            if branch := save_partial(self.wt, seen["before"], f"{label}"):
                self.state["old_branches"].append(branch)
                self.note(f"{label} was stopped in the middle. Its half-done work is in the branch {branch}")
        if self.stopping():
            raise End(PAUSED, f"you stopped the run before {label}")
        before = repo_state(self.wt)
        self.state["agents"][label] = {"before": before["HEAD"]}
        self.state.save()
        out.unlink(missing_ok=True)
        self.say(f"{label}: started")
        said = self.start(role, label, f"Read `{HERE / role}.md` and follow it exactly. Inputs: {inputs}, out={out}.")
        data = answer(role, out)
        if not data:
            self.note(f"{label} gave no valid JSON, so shipit asked for it one more time")
            data = self.ask(role, label, f"Your work is done, but {out} has no valid JSON. Save your JSON there now, in the form that `{HERE / role}.md` gives under Return. Do no other work.")
        self.check_repo(role, label, before)
        if not data:
            raise End(FAILED, f"{label} gave no result: {' '.join(said.split())[-300:] or 'no output'}")
        self.state["agents"][label] |= {"done": True, "after": run("git", "rev-parse", "HEAD", cwd=self.wt)}
        self.state.save()
        self.say(f"{label}: {data[ANSWERS[role][0]]}")
        return data

    def ask(self, role, label, prompt):
        """Give the session of an agent that ended one more prompt. Return its JSON after that. A bad new file never replaces a good old one."""
        session = next((s["id"] for s in reversed(self.state["sessions"]) if s["label"] == label and s.get("id")), None)
        if not session or self.stopping():
            return None
        out = self.run_dir / f"{label}.json"
        old = out.read_text() if out.exists() else None
        before = repo_state(self.wt)
        self.start(role, label, prompt, session)
        data = answer(role, out)
        if not data and old is not None:
            out.write_text(old)
        self.check_repo(role, label, before)
        return data

    def start(self, role, label, prompt, resume=None):
        """One session. Its cost goes to state.json. Return the last part of its reply."""
        out = self.run_dir / f"session-{label}{'-again' if resume else ''}.json"
        _, said, stats = claude(self.wt, role, prompt, out, resume=resume)
        self.state["sessions"].append({"label": label, "id": (read_json(out) or {}).get("session_id"), **stats})
        self.state.save()
        return said

    def check_repo(self, role, label, before):
        if role != "reviewer":
            return
        after = repo_state(self.wt)
        if changed := sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k)):
            raise End(NOT_CLEAN, f"the reviewer ({label}) changed the repo: {', '.join(changed)}")
