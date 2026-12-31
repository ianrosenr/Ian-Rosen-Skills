"""Starts the agents of an item build one after the other, and checks what each one gives back.

An agent that is done never runs a second time: state.json has its label, and its JSON file has the answer.
An agent that was stopped in the middle runs again. Its half-done work goes to a branch `old/...` first.
"""

import time

import providers
import usage_limits
from contracts import MODES
from repo_state import differences, new_files, repo_state
from run_record import FAILED, NOT_CLEAN, PAUSED, End, read_json
from sessions import headless
from shell import run
from worktrees import save_partial

ANSWERS = {"implementer": ("done", "andon", "failing"), "reviewer": ("clean", "findings", "andon"), "quick-agent": ("done", "andon", "failing", "clean", "findings", "risk"), "conflict-agent": ("done", "question", "failing"), "check-agent": ("done", "failing")}


def checks_only(mode):
    """True for an agent that gives a verdict about the work of another one. It must not change the repo."""
    return "verdict" in MODES[mode]["returns"]


def answer(mode, path):
    """The JSON of an agent, or None when it does not have the form that its instructions give."""
    key = "verdict" if checks_only(mode) else "status"
    data = read_json(path)
    if not data or data.get(key) not in ANSWERS[MODES[mode]["role"]]:
        return None
    findings = data.get("findings") or []
    if checks_only(mode) and (not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings) or (data["verdict"] == "findings") != bool(findings) and data["verdict"] in ("clean", "findings")):
        return None  # `clean` with findings, or `findings` with none
    return data


class Agents:
    def __init__(self, wt, run_dir, state, stopping, say):
        """stopping(): True when no new agent must start. say(text): tells the owner about a step."""
        self.wt, self.run_dir, self.state, self.stopping, self.say = wt, run_dir, state, stopping, say
        self.last = {}  # the stats of the newest session
        for key, empty in (("agents", {}), ("sessions", []), ("events", []), ("old_branches", [])):
            state.setdefault(key, empty)

    def note(self, text):
        """An event for the report: something that is not the normal way."""
        self.state["events"].append(text)
        self.state.save()

    def run(self, mode, label, prompt, added=()):
        """Run one agent, or give back the answer that it gave before. `label` names its files, for example impl-1.
        mode: its contract in rules/contracts.json. prompt(out): makes its first message, only when it starts. added: the texts that its rules also get."""
        out, seen = self.run_dir / f"{label}.json", self.state["agents"].get(label, {})
        if seen.get("done") and (data := answer(mode, out)):
            return data
        if seen:
            if branch := save_partial(self.wt, seen["before"], f"{label}"):
                self.state["old_branches"].append(branch)
                self.note(f"{label} was stopped in the middle. Its half-done work is in the branch {branch}")
        if self.stopping():
            raise End(PAUSED, f"you stopped the run before {label}")
        self.state["agents"][label] = {"before": run("git", "rev-parse", "HEAD", cwd=self.wt), "mode": mode, "added": list(added), "at": time.time()}
        self.state.save()
        out.unlink(missing_ok=True)
        text = prompt(out)
        before = repo_state(self.wt), new_files(self.wt)
        self.say(f"{label}: started")
        said, stopped = self.start(label, text)
        data = answer(mode, out)
        if not data and not stopped and "full" not in self.last and self.state["sessions"][-1].get("id"):  # no id: shipit stopped the session, so nothing can be asked
            self.note(f"{label} gave no valid JSON, so shipit asked for it one more time")
            data = self.ask(label, f"Your work is done, but {out} has no valid JSON: {'the file does not have the form of your Return part' if out.exists() else 'there is no file'}.\n"
                                   f"Save your JSON there now, in the form of your Return part. Check it with `python3 -m json.tool {out} >/dev/null && echo saved`.\nDo no other work: run no test and read no file.")
            if not data and "full" in self.last:  # the provider of the session cannot answer now: the step runs again from its start on another one
                self.keep_partial(label, self.last)
                said, stopped = self.start(label, text)
                data = answer(mode, out)
        self.check_repo(mode, label, before)
        if not data:
            raise End(FAILED, f"{label} gave no result: {' '.join(said.split())[-300:] or 'no output'}")
        self.state["agents"][label] |= {"done": True, "after": run("git", "rev-parse", "HEAD", cwd=self.wt)}
        self.state.save()
        self.say(f"{label}: {data['verdict' if checks_only(mode) else 'status']}")
        return data

    def ask(self, label, prompt):
        """Give the session of an agent that ended one more prompt. Return its JSON after that. A bad new file never replaces a good old one."""
        if not (mode := self.state["agents"][label].get("mode")):  # it ran in an older version of shipit
            return None
        session = next((s for s in reversed(self.state["sessions"]) if s["label"] == label and s.get("id")), None)
        if not session or self.stopping():
            return None
        if until := usage_limits.full_until(providers.of_session(session)):  # its provider reached its usage limit after the session
            self.last = {"provider": providers.of_session(session), "full": until}
            return None
        out = self.run_dir / f"{label}.json"
        old = out.read_text() if out.exists() else None
        before = repo_state(self.wt), new_files(self.wt)
        self.start(label, prompt, session["id"], providers.of_session(session))  # the id goes only to the program that started the session
        data = answer(mode, out)
        if not data and old is not None:
            out.write_text(old)
        self.check_repo(mode, label, before)
        return data

    def start(self, label, prompt, resume=None, provider=None):
        """One session. Its cost and its provider go to state.json. Return (the last part of its reply, True when it reached its cost limit)."""
        seen = self.state["agents"][label]
        out = self.run_dir / f"session-{label}{'-again' if resume else ''}.json"
        record = lambda stats: self.state["sessions"].append({"label": label, "id": (read_json(out) or {}).get("session_id"), **stats})  # noqa: E731
        _, said, stats = headless(self.wt, seen["mode"], prompt, out, seen["added"], resume=resume, provider=provider, on_full=lambda stats: (record(stats), self.keep_partial(label, stats)))
        record(stats)
        self.last = stats
        if stats.get("why"):
            self.say(f"{label}: it ran on {providers.name(stats['provider'])}, because {stats['why']}")
        if (model := stats.get("no_price")) and not any(model in e for e in self.state["events"]):
            self.note(f"rules/providers.json has no price for the model {model}, so the cost of its sessions is not known and their cost limit did not count")
        self.state.save()
        return said, "stopped" in stats

    def keep_partial(self, label, stats):
        """A session stopped at the usage limit of its provider. Keep its half-done work on a branch, so the next session of the step starts from the same commit."""
        seen = self.state["agents"][label]
        (self.run_dir / f"{label}.json").unlink(missing_ok=True)
        branch = save_partial(self.wt, seen["before"], label)
        if branch:
            self.state["old_branches"].append(branch)
        self.note(f"{label}: {providers.name(stats['provider'])} reached its usage limit, so the step ran again from its start on another provider" + (f". The half-done work is in the branch {branch}" if branch else ""))

    def check_repo(self, mode, label, before):
        if not checks_only(mode):
            return
        if changed := differences(before[0], repo_state(self.wt)):
            raise End(NOT_CLEAN, f"the reviewer ({label}) changed the repo: {', '.join(changed)}")
        if left := differences(before[1], new_files(self.wt)):  # they are in no commit, so the PR never has them
            self.note(f"{label} made or changed files that are not in git: {', '.join(left)}")
