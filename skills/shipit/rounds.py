"""The loop of one item build: implement, review, and at most two fixes, each with a review. The decisions are fixed here."""

import subprocess
import sys
from pathlib import Path

import automerge
from automerge import TEXT_FIX, only_docs_findings, text_fix
from run_record import ANDON, FAILING, NOT_CLEAN, End, read_json, write_json
from shell import run

LAST = 3  # never a fourth review


def changed_files(wt, start, end="HEAD"):
    return [f for f in run("git", "diff", "--no-renames", "--name-only", "-z", start, end, cwd=wt).split("\0") if f]


def changes_code(files):
    return any(not automerge.TEXT.search(f) for f in files)


def file_errors(wt, base):
    """What truth.py found wrong in the project files, and `base` did not have."""
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("truth.py")), "--base", base], cwd=wt, capture_output=True, text=True)
    return [line.removeprefix("block: ") for line in r.stdout.splitlines() if line.startswith("block: ")]


def question(data):
    """The question of an andon with its options, in one text."""
    andon = data.get("andon") or {}
    options = "; ".join(str(o) for o in andon.get("options") or [])
    return f"{andon.get('question') or 'no question given'}{' Why: ' + str(andon['why_blocking']) if andon.get('why_blocking') else ''}{' Options: ' + options if options else ''}"


class Rounds:
    """spec: the inputs that each agent gets (IMPLEMENTME.md, or the issue and the comments). items: the number of Done-when items, or 0: not known."""

    def __init__(self, agents, wt, run_dir, base, spec, items=0):
        self.agents, self.wt, self.run_dir, self.base, self.spec, self.items = agents, wt, run_dir, base, spec, items

    def implement(self, label, mode, extra=""):
        """Run the implementer. It says `done` and names open gaps, or it left changes that are not committed -> it goes back one time."""
        data = self.checked(self.agents.run("implementer", label, f"{self.spec}, mode {mode}{extra}"))
        if gaps := self.gaps(label, data):
            path = self.run_dir / f"findings-{label}.json"
            write_json(path, {"findings": [{"id": f"G-{k}", "problem": g} for k, g in enumerate(gaps, 1)]})
            self.agents.note(f"{label} said `done` with {len(gaps)} open gaps, so shipit sent it back one time")
            label += "b"
            data = self.checked(self.agents.run("implementer", label, f"{self.spec}, mode fix, findings file {path}"))
            if gaps := self.gaps(label, data):
                raise End(FAILING, f"the implementer said `done` two times with open gaps: {'; '.join(gaps)}")
        return label, data

    def checked(self, data):
        if data["status"] == "andon":
            raise End(ANDON, question(data), who="implementer")
        if data["status"] == "failing":
            raise End(FAILING, f"the implementer could not finish: {data.get('test_output') or 'it gave no reason'}")
        return data

    def gaps(self, label, data):
        """What the implementer left open. state.json keeps the answer: later, the folder can have changes of another agent."""
        seen = self.agents.state["agents"][label]
        if "gaps" in seen:
            return seen["gaps"]
        left = [x[3:] if x[2:3] == " " else x[2:] for x in run("git", "status", "--porcelain", "--untracked-files=no", cwd=self.wt).splitlines()]
        left = [f for f in left if f != "IMPLEMENTME.md"]
        seen["gaps"] = [str(g) for g in data.get("gaps") or []] + ([f"These changes are not committed: {', '.join(left)}"] if left else []) + file_errors(self.wt, self.base)
        self.agents.state.save()
        return seen["gaps"]

    def review(self, k, extra=""):
        label = f"review-{k}"
        data = self.agents.run("reviewer", label, f"{self.spec}, base {self.base}, round {k}, R={self.run_dir}{extra}")
        if data["verdict"] == "andon":
            raise End(ANDON, question(data), who="reviewer")
        ends = data["verdict"] == "clean" or (k == 1 and only_docs_findings(data))  # the PR can show the proof of this review
        if ends and self.proof_missing(data) and label not in self.agents.state.setdefault("asked", []):
            self.agents.state["asked"].append(label)
            self.agents.note(f"{label} had not one proof entry for each Done-when item, so shipit asked for them one time")
            again = self.agents.ask("reviewer", label, f"Your JSON in {self.run_dir / f'{label}.json'} does not have one `proof` entry for each Done-when item. Add the missing entries and save the full JSON there again. Change nothing else.")
            if again and again["verdict"] == "andon":
                raise End(ANDON, question(again), who="reviewer")
            if again and again["verdict"] == "clean" and data["verdict"] == "findings":  # it was only asked for the proof, so its findings stay open
                again |= {"verdict": "findings", "findings": data["findings"]}
                write_json(self.run_dir / f"{label}.json", again)
            data = again or data
        return data

    def proof_missing(self, review):
        if not changes_code(changed_files(self.wt, self.base)):
            return False
        proof = [p for p in review.get("proof") or [] if isinstance(p, dict)]
        return len(proof) < self.items or all(p.get("kind") == "docs" for p in proof)

    def findings(self, k, review):
        """The file with what the implementer must fix. A comment that nobody addressed is a finding too."""
        missed = [c for c in review.get("comments_unaddressed") or [] if isinstance(c, dict)]
        if not missed:
            return self.run_dir / f"review-{k}.json"
        path = self.run_dir / f"findings-review-{k}.json"
        write_json(path, {"findings": (review.get("findings") or []) + [{"id": f"C-{i}", "problem": f"The comment {c.get('id')} is not addressed: {c.get('why')}"} for i, c in enumerate(missed, 1)]})
        return path

    def run(self, mode):
        """Return (the result text, the number of the review whose proof counts). Each other end raises End."""
        steps = self.agents.state["agents"]  # label -> the commits before and after that agent
        label, data = self.implement("impl-1", mode)
        if steps["impl-1"]["before"] == steps[label]["after"] and (mode == "build" or any(c.get("action") == "changed" for c in data.get("comments") or [])):
            raise End(FAILING, "the implementer said `done`, but it made no commit")
        extra = f", implementer result {self.run_dir / f'{label}.json'}" if mode == "comments" else ""  # the reviewer judges the replies
        for k in range(1, LAST + 1):
            review = self.review(k, extra)
            if review["verdict"] == "clean" and not review.get("comments_unaddressed"):
                return f"clean after round {k}", k
            findings = self.findings(k, review)
            if k == LAST:
                raise End(NOT_CLEAN, f"round {k} findings", findings=[f"{f.get('id')}: {f.get('where', '')}: {f.get('problem')}" for f in read_json(findings)["findings"]])
            label, fix = self.implement(f"impl-{k + 1}", "fix", f", findings file {findings}")
            fix_base = steps[f"impl-{k + 1}"]["before"]
            if k == 1 and not review.get("comments_unaddressed") and text_fix(review, fix, changed_files(self.wt, fix_base, steps[label]["after"])):
                return TEXT_FIX, k
            extra = f", prior findings {findings}, implementer result {self.run_dir / f'{label}.json'}, fix_base {fix_base}"
