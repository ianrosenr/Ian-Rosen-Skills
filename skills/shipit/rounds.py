"""The loop of one item build: implement, review, and at most two fixes, each with a review. The decisions are fixed here."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

import automerge
import pr_threads
import review_input
from agent_input import block, message, page_paths, project_rules
from automerge import TEXT_FIX, only_docs_findings, text_fix
from contracts import RULES
from implementme_md import touch_files
from page_files import changes_page
from pr_proof import needs_proof
from repo_checks import passed
from run_record import ANDON, FAILED, FAILING, NOT_CLEAN, End, read_json, write_json
from security_review import SecurityReview
from shell import Stop, run

LAST = 3  # never a fourth review
HERE = Path(__file__).resolve().parent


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


def open_findings(path):
    """The findings of a file, with nothing else of that review."""
    return json.dumps({"findings": (read_json(path) or {}).get("findings") or []}, indent=1)


class Rounds:
    """spec: the file of the task (IMPLEMENTME.md, or the text of the issue). comments: the file of the review comments, only in a comment run.
    items: the number of Done-when items, or 0: not known. work: the task comes from a work chat (work.py). Then each fix gets a review,
    and a security review that did not run ends the build. security_base: a function that gives the commit that the security review compares with. None -> base."""

    def __init__(self, agents, wt, run_dir, base, spec, items=0, comments=None, work=False, security_base=None):
        self.agents, self.wt, self.run_dir, self.base, self.items, self.work, self.security_base = agents, wt, run_dir, base, items, work, security_base
        self.spec = spec.read_text().split("\n## Learn\n", 1)[0]  # those notes are for the owner
        self.comments = comments and comments.read_text()

    def implement(self, label, findings=None):
        """Run the implementer. It says `done` and names open gaps, or it left changes that are not committed -> it goes back one time."""
        data = self.implementer(label, findings)
        if gaps := self.gaps(label, data):
            path = self.run_dir / f"findings-{label}.json"
            write_json(path, {"findings": [{"id": f"G-{k}", "problem": g} for k, g in enumerate(gaps, 1)]})
            self.agents.note(f"{label} said `done` with {len(gaps)} open gaps, so shipit sent it back one time")
            label += "b"
            data = self.implementer(label, path)
            if gaps := self.gaps(label, data):
                raise End(FAILING, f"the implementer said `done` two times with open gaps: {'; '.join(gaps)}")
        return label, data

    def implementer(self, label, findings):
        mode = "implementer-" + ("fix-comments" if findings and self.comments else "fix" if findings else "comments" if self.comments else "build")
        data = self.agents.run(mode, label, lambda out: message(
            *project_rules(self.wt), block("task file", self.spec),
            *([block("comments", self.comments)] if self.comments else []),
            *([block("findings", open_findings(findings))] if findings else []),
            *([block("summary", said)] if findings and not self.comments and (said := self.summary()) else []),
            out=out, **page_paths(self.spec), **({"truth.py": HERE / "truth.py"} if self.comments else {})),
            [*(["implementer-work"] if self.work else []), *(["implementer-ui"] if changes_page(self.wt, [*touch_files(self.spec), *changed_files(self.wt, self.base)]) else [])])
        if data["status"] == "andon":
            raise End(ANDON, question(data), who="implementer")
        if data["status"] == "failing":
            raise End(FAILING, f"the implementer could not finish: {data.get('test_output') or 'it gave no reason'}")
        return data

    def summary(self):
        """The newest summary that an implementer of this run gave, or "". The PR opens with it, so the agent of a fix must see it to correct it."""
        done = sorted(x for x, seen in self.agents.state["agents"].items() if x.startswith("impl-") and seen.get("done"))
        return next((str(d["summary"]) for x in reversed(done) if (d := read_json(self.run_dir / f"{x}.json")) and d.get("summary")), "")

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

    def reviewer(self, k, prior=None):
        """Run the reviewer of round k. prior: the findings file and the result of the fix, and the commit before that fix."""
        files = changed_files(self.wt, self.base)
        mode = "reviewer-later" if prior else "reviewer-comments" if self.comments else "reviewer-round1" if self.proves(files) else "reviewer-round1-docs"
        findings, fix, fix_base = prior or (None, None, None)

        def prompt(out):
            self.agents.say(f"review-{k}: first the checks of the repo run")
            replies = list(pr_threads.newest(d for p in sorted(self.run_dir.glob("impl-*.json")) if (d := read_json(p))).values()) if self.comments else None
            notes = None if prior else (read_json(self.run_dir / f"{self.last_implementer()}.json") or {}).get("notes") or []
            look_at = changed_files(self.wt, fix_base) if prior else files
            codes = []
            text = message(
                *project_rules(self.wt), block("spec", self.spec),
                *([block("comments file", self.comments)] if self.comments else []),
                *([block("prior findings", open_findings(findings)), block("implementer result", json.dumps({key: fix[key] for key in ("fixed", "disputed", "notes") if fix.get(key)}, indent=1))] if prior else []),
                block("input", review_input.text(self.wt, self.base, self.spec, look_at, notes, replies, codes)),
                base=self.base, **({"fix_base": fix_base} if prior else {}), R=self.run_dir, out=out, tools=RULES, **{"browser.py": HERE / "browser.py"})
            if (ok := passed(codes)) is not None:  # a fact for the owner: the page and the chat of shipit home show it
                self.agents.state.setdefault("repo_checks", {})[str(k)] = {"passed": ok, "at": time.time()}
                self.agents.state.save()
                self.agents.say(f"review-{k}: the checks of the repo {'pass' if ok else 'failed'}")
            return text

        return self.agents.run(mode, f"review-{k}", prompt, [*(["reviewer-work"] if self.work else []), *(["reviewer-ui"] if mode != "reviewer-round1-docs" and changes_page(self.wt, files) else [])])

    def last_implementer(self):
        """The label of the implementer that ran last before this review."""
        return max((x for x in self.agents.state["agents"] if x.startswith("impl-")), key=lambda x: (int(re.search(r"\d+", x)[0]), x))

    def first_review(self):
        """The review of round 1 and the security review, at the same time. Return one answer with the findings of both."""
        security = SecurityReview(self.agents, self.wt, self.run_dir, self.security_base() if self.security_base else self.base)
        security.start()
        try:
            data = self.reviewer(1)
        except (End, Stop):
            security.end()  # its answer counts when the build continues
            if self.work and security.failed():
                security.forget()
            raise
        security.end()
        if self.work and data["verdict"] != "andon" and (why := security.failed()):
            security.forget()
            raise End(FAILED, f"the security review did not run: {why}")
        return security.add_to(data, self.run_dir / "review-1.json")

    def review(self, k, prior=None):
        label = f"review-{k}"
        data = self.reviewer(k, prior) if prior else self.first_review()
        if data["verdict"] == "andon":
            raise End(ANDON, question(data), who="reviewer")
        ends = data["verdict"] == "clean" or (k == 1 and not self.work and only_docs_findings(data))  # the PR can show the proof of this review
        if ends and self.proof_missing(data) and label not in self.agents.state.setdefault("asked", []):
            self.agents.state["asked"].append(label)
            self.agents.note(f"{label} had not the full proof (each Done-when item, the real run, the lines before the merge), so shipit asked for it one time")
            out = self.run_dir / f"{label}.json"
            again = self.agents.ask(label, f"Your JSON in {out} does not have one `proof` entry for each Done-when item. They are under `## Done when` of the spec.\n"
                                           "Add one entry for each item with no proof, and `real_run` and `before_you_merge` when they are not there. Run each one now at HEAD, by your Proof rules. Keep the other entries as they are.\n"
                                           "The run shows that an item does not work -> change `verdict` to `findings` and add the finding. Else change no other key.\n"
                                           f"Save the full JSON in {out} again and check it with `python3 -m json.tool`.")
            if again and again["verdict"] == "andon":
                raise End(ANDON, question(again), who="reviewer")
            if again and again["verdict"] == "clean" and data["verdict"] == "findings":  # it was only asked for the proof, so its findings stay open
                again |= {"verdict": "findings", "findings": data["findings"]}
                write_json(self.run_dir / f"{label}.json", again)
            data = again or data
        return data

    def proves(self, files):
        """True when the change needs proof. In a work chat, a text that agents follow needs it too."""
        return bool(needs_proof(files)) if self.work else changes_code(files)

    def proof_missing(self, review):
        if not self.proves(changed_files(self.wt, self.base)):
            return False
        proof = [p for p in review.get("proof") or [] if isinstance(p, dict)]
        short = isinstance(review.get("real_run"), dict) and isinstance(review.get("before_you_merge"), list) and review["before_you_merge"]
        return len(proof) < self.items or all(p.get("kind") == "docs" for p in proof) or not short

    def findings(self, k, review):
        """The file with what the implementer must fix. A comment that nobody addressed is a finding too."""
        missed = [c for c in review.get("comments_unaddressed") or [] if isinstance(c, dict)]
        if not missed:
            return self.run_dir / f"review-{k}.json"
        path = self.run_dir / f"findings-review-{k}.json"
        write_json(path, {"findings": (review.get("findings") or []) + [{"id": f"C-{i}", "problem": f"The comment {c.get('id')} is not addressed: {c.get('why')}"} for i, c in enumerate(missed, 1)]})
        return path

    def run(self):
        """Return (the result text, the number of the review whose proof counts). Each other end raises End."""
        steps = self.agents.state["agents"]  # label -> the commits before and after that agent
        label, data = self.implement("impl-1")
        if self.work and not changed_files(self.wt, self.base):  # the commits of an earlier run count: this review reads them too
            raise End(FAILING, "the implementer said `done`, but the branch has no change")
        if not self.work and steps["impl-1"]["before"] == steps[label]["after"] and (not self.comments or any(c.get("action") == "changed" for c in data.get("comments") or [])):
            raise End(FAILING, "the implementer said `done`, but it made no commit")
        prior = None
        for k in range(1, LAST + 1):
            review = self.review(k, prior)
            if review["verdict"] == "clean" and not review.get("comments_unaddressed"):
                return f"clean after round {k}", k
            findings = self.findings(k, review)
            if k == LAST:
                raise End(NOT_CLEAN, f"round {k} findings", findings=[f"{f.get('id')}: {f.get('where', '')}: {f.get('problem')}" for f in read_json(findings)["findings"]])
            label, fix = self.implement(f"impl-{k + 1}", findings)
            fix_base = steps[f"impl-{k + 1}"]["before"]
            if k == 1 and not self.work and not review.get("comments_unaddressed") and text_fix(review, fix, changed_files(self.wt, fix_base, steps[label]["after"])):
                return TEXT_FIX, k
            prior = (findings, fix, fix_base)
