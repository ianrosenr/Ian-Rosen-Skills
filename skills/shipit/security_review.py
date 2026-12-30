"""Runs the security review of a change: one agent that only reads, at the same time as the first review of rounds.py.

Cloudflare's scripts (vendor/security-audit) make its prompt and check its answer. Its findings go into review-1.json with the ids S-<n>,
so the implementer fixes them in the same round as the other findings, and the next review checks the fix.
It cannot run -> the build continues with a note, and automerge.py leaves the PR to the owner.
"""

import subprocess
from concurrent.futures import ThreadPoolExecutor

from contracts import ROOT
from run_record import PAUSED, End, read_json, write_json
from sessions import headless
from shell import run

MODE, LABEL = "security-reviewer", "security-1"
SCRIPTS = ROOT / "vendor" / "security-audit" / "diff-review"
NOTHING = 10  # exit code of build-packet.cjs: only documents, tests, lock files or generated files changed
PARTLY = 4  # exit code of gate.cjs: the change was too large for the prompt


def node(script, *args, cwd):
    """(exit code, last error line) of one of Cloudflare's scripts."""
    try:
        r = subprocess.run(["node", str(SCRIPTS / script), *map(str, args)], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    except OSError as e:
        return 2, str(e)
    return r.returncode, " ".join(r.stderr.split())[-300:]


def finding(k, f):
    """A finding of the security agent, in the form of the reviewer's findings."""
    return {"id": f"S-{k}", "type": "security", "where": f"{f['file']}:{f['line']}", "problem": f"{f['title']}. {f['impact']}", "rule": f.get("cwe") or f.get("category") or "security",
            "evidence": f"{f.get('path', '')} Missing: {f.get('missing_control', '')}", "fix": f.get("fix", ""), "severity": f["severity"], "confidence": f["confidence"]}


class SecurityReview:
    def __init__(self, agents, wt, run_dir, base):
        self.agents, self.wt, self.run_dir, self.base = agents, wt, run_dir, base
        self.steps, self.out, self.future = agents.state["agents"], run_dir / f"{LABEL}.json", None
        self.packet, self.meta, self.session = (run_dir / f"session-{LABEL}{end}" for end in ("-packet.md", "-meta.json", ".json"))

    def start(self):
        """Start the agent in the background. It is done, or a fix came after the first review -> do nothing."""
        if self.steps.get(LABEL, {}).get("done") or "impl-2" in self.steps:
            return
        if self.agents.stopping():
            raise End(PAUSED, f"you stopped the run before {LABEL}")
        self.steps[LABEL] = {"before": run("git", "rev-parse", "HEAD", cwd=self.wt), "mode": MODE, "added": []}
        self.agents.state.save()
        code, error = node("build-packet.cjs", "--base", self.base, "--head", "HEAD", "--no-merge-base", "--out", self.packet, "--meta", self.meta, cwd=self.wt)
        if code == NOTHING:
            return self.save({"verdict": "clean", "skipped": "the change has nothing for a security review"})
        if code:
            return self.save({"status": "failed", "reason": f"the prompt was not made: {error}"})
        self.agents.say(f"{LABEL}: started")
        pool = ThreadPoolExecutor(1)
        self.future = pool.submit(self.work)
        pool.shutdown(wait=False)

    def work(self):
        """(the answer, the cost of each session). It runs in a thread, so it does not write state.json."""
        costs, checked, why = [], self.session.with_name(f"session-{LABEL}-checked.json"), ""
        for _ in range(2):  # one more try when it gives no valid answer
            ok, said, stats = headless(self.wt, MODE, self.packet.read_text(), self.session)
            costs.append({"label": LABEL, "id": (read_json(self.session) or {}).get("session_id"), **stats})
            code, why = node("gate.cjs", "--input", self.session, "--meta", self.meta, "--repo", self.wt, "--fail-on", "never", "--show-low", "low", "--json", checked, cwd=self.wt) if ok else (2, said)
            if code in (0, PARTLY):
                found = [finding(k, f) for k, f in enumerate(read_json(checked)["findings"], 1)]
                return {"verdict": "findings" if found else "clean", "findings": found, **({"partly": True} if code == PARTLY else {})}, costs
            if self.agents.stopping() or "stopped" in stats:
                break
        return {"status": "failed", "reason": why or "no valid answer"}, costs

    def save(self, answer):
        write_json(self.out, answer)
        self.steps[LABEL] |= {"done": True, "after": self.steps[LABEL]["before"]}
        self.agents.state.save()
        if answer.get("status") == "failed":
            self.agents.note(f"the security review did not run, so shipit does not merge the PR alone: {answer['reason']}")
        if answer.get("partly"):
            self.agents.note("the change is too large for the prompt of the security review: it had to find a part of the change itself")
        self.agents.say(f"{LABEL}: {'not needed' if answer.get('skipped') else answer.get('verdict') or answer['status']}")

    def end(self):
        """Wait for the agent, and keep its cost and its answer."""
        if self.future:
            answer, costs = self.future.result()
            self.future = None
            self.agents.state["sessions"] += costs
            self.save(answer)

    def failed(self):
        """Why the review did not run, or None."""
        answer = read_json(self.out) or {}
        return answer.get("reason") if answer.get("status") == "failed" else None

    def forget(self):
        """The next start of this build runs the review again."""
        self.steps.pop(LABEL, None)
        self.agents.state.save()

    def add_to(self, review, path):
        """The first review with the security findings in it. path: its file, which gets them too."""
        found = (read_json(self.out) or {}).get("findings") or []
        if not found or review["verdict"] == "andon":
            return review
        review = {**review, "verdict": "findings", "findings": [f for f in review.get("findings") or [] if not str(f.get("id")).startswith("S-")] + found}
        write_json(path, review)
        return review
