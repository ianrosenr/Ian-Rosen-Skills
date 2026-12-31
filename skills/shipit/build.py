"""Builds one item, or answers the review comments of one PR. Code runs each step. Only the agents are sessions of the chosen provider.

    python3 build.py [--tick T-a=repo#n,T-b=repo#n] [--wave] [--stop-file <path>] [--on <commit>]    build the IMPLEMENTME.md of this folder, on its branch t-<n>-...
    python3 build.py <PR#>                                              address the open review comments of a shipit PR

Build: checks -> issue -> implementer -> reviewer -> at most two fixes, each with a review (rounds.py) -> PR -> CI checks -> report.
--on: the head of the open PR that the item needs. The build ends before its own PR. The next start with no --on puts it on main and opens the PR (on_pr.py).
Comments: checkout -> implementer -> reviews in the same way -> push -> one reply on each thread -> report.
The run dir is `<common git dir>/shipit/T-<n>/`, or `comments-<k>/` in it. state.json there has each step that is done, so a run that
stopped continues at the next step. result.json says how it ended (run_record.py has the states). It merges nothing and never pushes to main.
Ctrl+C one time: the running agent finishes, then the build pauses. Two times: the agent stops now.
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import automerge
import ctrl_c
import drafts
import on_pr
import pr_body
import pr_threads
import providers
import run_report
import sessions
import stored_check
import terminal
from agent_input import block, message
from agents import Agents
from checks import line as checks_line
from checks import wait_checks
from failure_report import save_report
from implementme_md import bad_touch, questions, questions_none, warnings
from plan_md import check_items
from repo_state import differences, repo_state
from rounds import Rounds, changed_files, changes_code
from run_lock import one_build
from run_record import BUILT, FAILED, NOT_CLEAN, OUTDATED, PAUSED, PR, SETTLED, STOPPED, End, State, archive, can_continue, plan_hash, read_json, write_json
from shell import Stop, common_dir, run
from worktrees import save_partial

HERE = Path(__file__).resolve().parent
CI_TIMEOUT = 1200  # seconds to wait for the CI checks of the PR
ITEM_BRANCH = re.compile(r"t-\d+-")  # shipit pushes only to the branch of an item
NOW = lambda: datetime.datetime.now(datetime.timezone.utc)  # noqa: E731


class Build:
    """What each mode shares, also work.py: the run dir, the state, the agents, the push, the PR and the end of the run."""

    def __init__(self, wt, stopping, say, repo=None):
        """repo: its name on GitHub, or an empty text: it has none. None -> ask GitHub."""
        self.wt, self.common, self.stopping, self.say = wt, common_dir(wt), stopping, say
        self.repo = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=wt) if repo is None else repo
        self.item = self.title = self.line = self.goal = self.run_dir = self.state = self.agents = self.issue = None
        self.spec_file = None

    def open(self, run_dir, new, mode):
        """Take the run dir. new: start from zero, and keep the files of the earlier build in run-<k>/."""
        self.run_dir = run_dir
        run_dir.mkdir(parents=True, exist_ok=True)
        one_build(run_dir, self.wt, self.item)
        if new:
            archive(run_dir)
        (run_dir / "result.json").unlink(missing_ok=True)
        self.state = State(run_dir / "state.json")
        self.agents = Agents(self.wt, run_dir, self.state, self.stopping, self.say)
        self.state.setdefault("started", NOW().strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.state.save(mode=mode)

    def head(self):
        return run("git", "rev-parse", "HEAD", cwd=self.wt)

    def reviews(self):
        """The answer of each review that ran, in order."""
        return [d for k in (1, 2, 3) if self.done(f"review-{k}") and (d := read_json(self.run_dir / f"review-{k}.json"))]

    def implementations(self):
        """[(label, answer)] of each implementer that ran, in order."""
        labels = sorted(x for x in self.state["agents"] if x.startswith("impl-") and self.done(x))
        return [(x, d) for x in labels if (d := read_json(self.run_dir / f"{x}.json"))]

    def done(self, label):
        return self.state["agents"].get(label, {}).get("done")

    def push(self):
        branch = run("git", "branch", "--show-current", cwd=self.wt)
        if not ITEM_BRANCH.match(branch):
            raise Stop(f"the branch {branch or '(none)'} is not a branch t-<n>-..., so shipit does not push it")
        self.push_to(branch)
        return branch

    def push_to(self, branch, commit="HEAD"):
        there = run("git", "ls-remote", "origin", f"refs/heads/{branch}", cwd=self.wt)
        sha = run("git", "rev-parse", commit, cwd=self.wt)
        if there.split("\t")[0] == sha:
            return drafts.pushed(self.common, branch, sha)  # the run stopped just after the push
        with drafts.pushing(self.wt, self.common, branch, sha, note=self.agents.note):
            run("git", "push", "-q", "-u", "origin", f"{commit}:refs/heads/{branch}", cwd=self.wt)

    def find_pr(self, branch):
        """The open PR of a branch of this repo, or None. A PR from a fork can have a branch with the same name: it is never ours."""
        found = json.loads(run("gh", "pr", "list", "--state", "open", "--head", branch, "--json", "number,url,body,isCrossRepository", cwd=self.wt) or "[]")
        return next((p for p in found if not p.get("isCrossRepository")), None)

    def open_pr(self, branch, title, body, images, base="main"):
        """Open the PR one time. GitHub does not take the screenshots -> the PR opens without them."""
        file = self.run_dir / "pr-body.md"
        pr = self.find_pr(branch)
        if not pr:
            self.state.save(opening=branch)  # so a run that stops after this still knows that the PR is its own
        for with_images in ([True, False] if images else [True]) if not pr else []:
            file.write_text(body(with_images))
            more = [x for p in images for x in ("--attach", p)] if with_images else []
            try:
                drafts.create(self.wt, ["--base", base, "--head", branch, "--title", title, "--body-file", str(file), *more], self.agents.note)
            except Stop as e:
                if not with_images or not images:
                    raise
                self.agents.note(f"the screenshots are not in the PR: {e}")
            if pr := self.find_pr(branch):
                break
        if not pr:
            raise Stop("gh pr create gave no error, but GitHub shows no open PR")
        self.state.save(pr=str(pr["number"]), url=pr["url"], pr_at=time.time())
        self.manage(branch)

    def manage(self, branch):
        """The PR that this build opened is a draft that shipit marks ready."""
        if self.state.get("opening") == branch:
            drafts.register(self.common, int(self.state["pr"]), branch, self.head())

    def edit_pr(self, number, body, images):
        """Change the text of the PR. GitHub does not take the screenshots -> the text goes without them."""
        file = self.run_dir / "pr-body.md"
        for with_images in [True, False] if images else [True]:
            file.write_text(body(with_images))
            try:
                run("gh", "pr", "edit", number, "--body-file", str(file), *([x for p in images for x in ("--attach", p)] if with_images else []), cwd=self.wt)
                break
            except Stop as e:
                if not with_images or not images:
                    raise
                self.agents.note(f"the screenshots are not in the PR: {e}")

    def summary(self, section="## Change"):
        """The newest summary of the implementer. None -> that section of the task file."""
        for _, data in reversed(self.implementations()):
            if data.get("summary"):
                return str(data["summary"])
        return self.spec_file.read_text().split(section, 1)[-1].split("\n## ", 1)[0].strip()

    def wait_for_checks(self, pr):
        self.say(f"PR {pr}: waiting for its checks")
        self.state.save(checks=checks_line(*wait_checks(pr, cwd=self.wt, timeout=CI_TIMEOUT), CI_TIMEOUT), checks_at=time.time())
        try:
            drafts.promote(self.wt, self.common, int(pr))
        except Stop as e:  # the next look of shipit or of shipit home tries again
            self.agents.note(f"PR {pr} is not marked ready yet: {e}")

    def cost(self):
        """The tables of cost.py. A report without them is still a report."""
        known = [s for s in self.state["sessions"] if s.get("id")]
        pairs = {s["label"]: str(file) for s in known if (file := providers.adapter(providers.of_session(s)).transcript(s["id"]))}
        if not pairs:
            names = ", ".join(dict.fromkeys(providers.name(providers.of_session(s)) for s in known))
            return f"The token tables are not there: cost.py cannot read the session files of {names}." if known else "The token tables are not there: no session gave its id."
        r = subprocess.run([sys.executable, str(HERE / "cost.py"), str(self.spec_file), str(self.run_dir), *(f"{k}={v}" for k, v in pairs.items())], capture_output=True, text=True)
        if r.returncode:
            return f"The token tables are not there: {' '.join(r.stderr.split())[-200:]}"
        (self.run_dir / "cost.txt").write_text(r.stdout)
        return r.stdout.split("\nAll context items", 1)[0].strip()

    def sizes(self):
        """{part: (files, lines added, lines removed)} of the change."""
        out = {"src": [0, 0, 0], "tests": [0, 0, 0], "other (docs, config, lock, generated)": [0, 0, 0]}
        for row in run("git", "diff", "--numstat", "--no-renames", self.state["base"], "HEAD", cwd=self.wt).splitlines() if self.state.get("base") else []:
            added, removed, path = row.split("\t", 2)
            other = automerge.TEXT.search(path) or re.search(r"\.(json|ya?ml|toml|lock|cfg|ini|svg|d2)$|lock\b", path)
            part = out["tests" if automerge.TEST.search(path) else list(out)[2] if other else "src"]
            part[0] += 1
            part[1] += int(added) if added.isdigit() else 0
            part[2] += int(removed) if removed.isdigit() else 0
        return out

    def item_type(self):
        files = changed_files(self.wt, self.state["base"]) if self.state.get("base") else []
        if files and all(f.startswith("docs/") or f == "plan.md" for f in files):
            return "page"
        return "infra" if "deploy or CI" in automerge.critical(dict.fromkeys(files, 0), "", "") else "code"

    def facts(self, end, ended):
        """The facts of the run, for result.json and for a report."""
        state = self.state
        answers = [(x, d) for x in sorted(state["agents"], key=lambda x: (x.partition("-")[2][:1], x)) if self.done(x) and (d := read_json(self.run_dir / f"{x}.json"))]
        facts = {
            "state": end.state, "reason": str(end.reason or ""), "result": state.get("result", "") if end.state == PR else "", "repo": self.repo, "item": self.item, "title": self.title,
            "line": self.line, "goal": self.goal, "mode": state["mode"], "folder": str(self.wt), "pr": state.get("pr"), "url": state.get("url"), "checks": state.get("checks", ""),
            "started": state["started"], "ended": ended.strftime("%Y-%m-%dT%H:%M:%SZ"), "sessions": state["sessions"], "steps": state["agents"], "events": state["events"],
            "old_branches": state["old_branches"], "answers": answers, "plan_notes": read_json(self.run_dir / "plan-notes.json") or {}, "implementations": self.implementations(), "reviews": self.reviews(),
            "comments": list(pr_threads.newest([d for _, d in self.implementations()]).values()), "plugin": sessions.plugin_commit(),
            "providers": [providers.name(n) for n in dict.fromkeys(providers.of_session(s) for s in state["sessions"])], "learn": (self.common / "irs-learn").exists(),
        }
        started = datetime.datetime.strptime(state["started"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        facts["minutes"] = round((ended - started).total_seconds() / 60, 1)
        if end.more.get("findings"):
            facts["reason"] += ": " + " | ".join(end.more["findings"])
        return facts

    def finish(self, end):
        """Write result.json first, then the report. A report that fails never hides the result."""
        state, ended = self.state, NOW()
        if end.state in SETTLED and (plan := self.wt / "IMPLEMENTME.md").exists():
            state.save(settled=plan_hash(plan.read_text()))  # as it is now: a change by the build is no correction
        facts = self.facts(end, ended)
        answers = facts["answers"]
        path = self.run_dir / "report.md"
        facts["report"] = "none: the build is not at its end"
        short = {k: facts[k] for k in ("state", "reason", "result", "item", "mode", "pr", "url", "checks", "old_branches", "minutes")}
        short |= {"head": self.head(), "usd": round(sum(s.get("usd") or 0 for s in state["sessions"]), 2), "rounds": len(facts["reviews"]), "findings": sum(len(d.get("findings") or []) for d in facts["reviews"]),
                  "security_notes": run_report.notes([d for _, d in answers])[1], "next": run_report.next_step(facts)}
        write_json(self.run_dir / "result.json", short)
        if end.state not in (PAUSED, BUILT):
            try:
                facts |= {"cost": self.cost(), "sizes": self.sizes(), "type": self.item_type(), "implementme": self.implementme_version()}
                path.write_text(run_report.report(facts))
                saved = save_report(path, f"{ended:%Y-%m-%d}-{self.repo.split('/')[-1]}-{self.item}")
                lines = sum(a + r for part, (_, a, r) in facts["sizes"].items() if part in ("src", "tests"))
                write_json(self.run_dir / "result.json", {**short, "lines": lines, "saved_report": saved})
                facts["report"] = saved
            except Exception as e:  # the report is for the daily review. The owner needs the result above
                facts["report"] = f"not written: {type(e).__name__}: {e}"
        print(terminal.fit(run_report.terminal(facts)), flush=True)

    def implementme_version(self):
        m = re.search(r"\| implementme: (\S+)", self.spec_file.read_text()) if self.spec_file and self.spec_file.exists() else None
        return m.group(1) if m else "not known"


class ItemBuild(Build):
    """Build mode."""

    def __init__(self, wt, stopping, say, ticks=(), wave=False, on=None):
        super().__init__(wt, stopping, say)
        self.on = on
        self.ticks, self.wave, self.file = dict(ticks), wave, wt / "IMPLEMENTME.md"

    def prepare(self):
        """Check that the build can start. Then continue the run that stopped, or start from zero."""
        branch = run("git", "branch", "--show-current", cwd=self.wt)
        m = re.match(r"t-(\d+)-", branch)
        if not m:
            raise End(STOPPED, f"the branch is {branch or '(none)'}, not t-<n>-.... /irs:implementme makes the branch and IMPLEMENTME.md")
        self.item = f"T-{m.group(1)}"
        run_dir = self.common / "shipit" / self.item
        self.spec_file = run_dir / "IMPLEMENTME.md"
        old = read_json(run_dir / "state.json") or {}
        unfinished = can_continue(run_dir) and old.get("base")
        publishing = unfinished and old.get("result") and not self.file.exists()  # the build is clean, and IMPLEMENTME.md is already removed
        if not self.file.exists() and not publishing:
            raise End(STOPPED, f"no IMPLEMENTME.md in {self.wt}. Write it with /irs:implementme {self.item}")
        text = (self.spec_file if publishing else self.file).read_text()
        if not questions_none(text):
            raise End(STOPPED, f"answer the questions of IMPLEMENTME.md first (/irs:implementme {self.item}): {' '.join(questions(text).split())[:300]}")
        if problem := bad_touch(text):
            raise End(STOPPED, f"IMPLEMENTME.md does not say which files the item changes: {problem}")
        self.title = re.sub(r"^#\s*(T-\d+:\s*)?", "", text.splitlines()[0]).strip()
        self.line = next((x[2:] for x in text.splitlines() if x.startswith("> ")), f"- [ ] {self.item}: {self.title}")
        self.goal = text.split("## Change", 1)[-1].split("\n## ", 1)[0].strip().split("\n")[0]
        plan = plan_hash(text)
        go_on = publishing or (unfinished and old.get("plan") == plan)
        earlier = (run_dir / "state.json").exists() or (run_dir / "report.md").exists()
        dirty = [x for x in run("git", "status", "--porcelain", "--untracked-files=no", cwd=self.wt).splitlines() if not x.endswith("IMPLEMENTME.md")]
        if dirty and not (go_on or earlier):
            raise End(STOPPED, f"{self.wt} has changes that are not committed: {', '.join(x.strip() for x in dirty[:5])}. Commit them or remove them")
        self.open(run_dir, not go_on, "build (wave)" if self.wave else "build")
        if go_on:
            return
        start = self.on or run("git", "merge-base", "origin/main", "HEAD", cwd=self.wt)
        if old.get("on") and not old.get("landed") and not self.on:  # the earlier build was on a PR that is merged now: start from main
            start = run("git", "rev-parse", "origin/main", cwd=self.wt)
        if earlier or re.search(r"(?m)^issue: #\d", text):  # the commits of the earlier build stay on a branch, and this one starts from zero
            if kept := save_partial(self.wt, start, "earlier-build"):
                self.state["old_branches"].append(kept)
        self.state.save(plan=plan, base=start, **(on_pr.start(self.wt, self.on) if self.on else {}))
        for problem in warnings(text, self.wt):
            self.say(f"warning, IMPLEMENTME.md is not in the fixed form: {problem}")
            self.agents.note(f"IMPLEMENTME.md is not in the fixed form: {problem}")

    def make_issue(self):
        text = self.file.read_text()
        title = f"{self.item}: {self.title}"
        learn, body = self.run_dir / "LEARN-PLAN.md", self.file
        if learn.exists():  # only the owner needs it, so it is in the issue and not in the task of the agents
            body = self.run_dir / "issue-body.md"
            body.write_text(f"{text.strip()}\n\n{learn.read_text().strip()}\n")
        m = re.search(r"(?m)^issue: #(\d+)", text)
        if m and self.state.get("issue") != m.group(1):
            run("gh", "issue", "edit", m.group(1), "--body-file", str(body), cwd=self.wt)
        if not m:
            found = json.loads(run("gh", "issue", "list", "--state", "open", "--search", f'"{title}" in:title', "--json", "number,title", cwd=self.wt) or "[]")
            number = next((str(i["number"]) for i in found if i["title"] == title), None)  # made by a run that stopped before it wrote the number
            if not number:
                number = run("gh", "issue", "create", "--title", title, "--body-file", str(body), cwd=self.wt).splitlines()[-1].rstrip("/").split("/")[-1]
            if not number.isdigit():
                raise Stop(f"gh gave no issue number: {number}")
            text = re.sub(r"(?m)^issue: .*$", f"issue: #{number}", text, count=1)
            if f"issue: #{number}" not in text:
                text = text.replace("\n", f"\nissue: #{number}\n", 1)
            self.file.write_text(text)
        self.state.save(issue=re.search(r"(?m)^issue: #(\d+)", text).group(1))
        self.spec_file.write_text(text)

    def run(self):
        self.prepare()
        if self.state.get("landed"):
            run("git", "merge", "-q", "--ff-only", self.state["landed"], cwd=self.wt)  # the run stopped just before this. Else it changes nothing
        self.build()
        if self.state.get("on") and not self.state.get("landed"):
            if self.on:
                raise End(BUILT, "its PR opens after the merge of the PR that it is built on")
            self.land()
            self.build()
        self.publish()
        raise End(PR, "")

    def build(self):
        """The agents of the item, until the last review is clean."""
        if not self.state.get("result"):
            self.make_issue()
            items = len(re.findall(r"(?m)^\s*- ", self.spec_file.read_text().split("## Done when", 1)[-1].split("\n## ", 1)[0]))
            rounds = Rounds(self.agents, self.wt, self.run_dir, self.state["base"], self.file, items)
            text, k = rounds.run()
            self.state.save(result=text, proof_of=k, built=self.head())

    def land(self):
        """The PR that the item was built on is merged: put the branch on main. That PR changed before its merge -> the reviews run again."""
        branch, on = run("git", "branch", "--show-current", cwd=self.wt), self.state["on"]
        if self.head() != self.state["built"]:
            raise End(NOT_CLEAN, "the branch changed after the last review")
        commit = on_pr.move_to_main(self.wt, on, branch)
        if not commit:
            old = f"old/{branch}-{self.head()[:7]}"
            run("git", "branch", "-f", old, "HEAD", cwd=self.wt)
            raise End(OUTDATED, f"the PR that it was built on changed in the same lines before its merge. The work is in the branch {old}")
        changed = on_pr.changed_since(self.wt, on, self.state["on_start"])
        if changed:
            self.agents.note(f"the PR that the item was built on changed before its merge ({', '.join(changed[:5])}), so the reviews ran again")
            self.forget_reviews()
        self.state.save(landed=commit, base=run("git", "rev-parse", "origin/main", cwd=self.wt), built=commit, result="" if changed else self.state["result"])
        run("git", "merge", "-q", "--ff-only", commit, cwd=self.wt)

    def forget_reviews(self):
        """Keep only the first implementer. The files of the others go to a folder, because automerge.py reads the newest review here."""
        folder = self.run_dir / "before-merge"
        folder.mkdir(exist_ok=True)
        for label in [x for x in self.state["agents"] if x not in ("impl-1", "impl-1b")]:
            del self.state["agents"][label]
            if (file := self.run_dir / f"{label}.json").exists():
                file.replace(folder / file.name)
        self.state["asked"] = []

    def publish(self):
        """Each step here first looks if it is already done."""
        learn = self.learn()
        plan_repo = re.search(r"(?m)^plan: (\S+)", self.spec_file.read_text())
        if self.file.exists():
            run("git", "rm", "-q", "-f", "--ignore-unmatch", "IMPLEMENTME.md", cwd=self.wt)
            self.file.unlink(missing_ok=True)
        plan = self.wt / "plan.md"
        if not plan_repo and plan.exists() and "plan.md" in run("git", "ls-files", "plan.md", cwd=self.wt):  # macOS ignores case: PLAN.md of another project is not the plan
            with plan.open(newline="") as f:
                before = f.read()
            after = check_items(before, [self.item, *self.ticks], prs=self.ticks)
            with plan.open("w", newline="") as f:
                f.write(after)
            run("git", "add", "plan.md", cwd=self.wt)
        if run("git", "diff", "--cached", "--name-only", cwd=self.wt):
            run("git", "commit", "-q", "-m", f"{self.item}: done", cwd=self.wt)
        review = read_json(self.run_dir / f"review-{self.state['proof_of']}.json") or {}
        code = changes_code(changed_files(self.wt, self.state["base"], self.state["built"]))
        stored_check.write(self.run_dir, review, code)
        branch = self.push()
        marker = f"plan.md is in {plan_repo.group(1)}. The next /irs:shipit wave there checks {self.item}." if plan_repo else ""
        body = lambda images: pr_body.body(self.summary(), pr_body.proof(review, code, images), self.state["issue"], marker, learn)  # noqa: E731
        self.open_pr(branch, f"{self.item}: {self.title}", body, [p for p in pr_body.screenshots(review) if Path(p).is_file()] if code else [])
        self.wait_for_checks(self.state["pr"])

    def learn(self):
        """The Learn section, or an empty text. Only an owner who reads each plan gets it from a wave."""
        approve = (self.common / "irs-approve-plans").exists() or (self.common / "irs-review").is_file()
        if not (self.common / "irs-learn").exists() or (self.wave and not approve):
            return ""
        out = self.run_dir / "learn.md"
        if not out.exists() and "learn" not in self.state.setdefault("asked", []):
            self.state["asked"].append("learn")
            self.say("learn: started")
            self.state["agents"]["learn"] = {"mode": "learn-writer", "added": []}
            before = repo_state(self.wt)
            self.agents.start("learn", message(block("IMPLEMENTME.md", self.spec_file.read_text()), base=self.state["base"], out=out))
            if changed := differences(before, repo_state(self.wt)):  # nobody reviewed it
                raise End(NOT_CLEAN, f"the Learn writer changed the repo: {', '.join(changed)}")
        text = out.read_text() if out.exists() else ""
        if "## Learn" not in text:
            self.agents.note("the Learn writer gave no section, so the PR has none")
            return ""
        return text[text.index("## Learn"):]


class CommentBuild(Build):
    """Comment mode."""

    def __init__(self, wt, stopping, say, number):
        super().__init__(wt, stopping, say)
        self.number = number

    def prepare(self):
        pr = json.loads(run("gh", "pr", "view", self.number, "--json", "number,title,body,headRefName,state,url", cwd=self.wt))
        m = re.match(r"(T-\d+): (.*)", pr["title"])
        if pr["state"] != "OPEN" or not m:
            raise End(STOPPED, f"PR #{self.number} is not an open PR of an item (its title is: {pr['title']})")
        self.item, self.title = m.groups()
        if not ITEM_BRANCH.match(pr["headRefName"]):  # before an agent starts: push() refuses this branch after the paid work
            raise End(STOPPED, f"the branch {pr['headRefName']} of PR #{self.number} is not a branch t-<n>-..., so shipit does not push to it")
        self.line, self.goal = f"- [ ] {self.item}: {self.title}", f"Address the review comments of PR #{self.number}."
        folder = self.common / "shipit" / self.item
        runs = sorted(folder.glob("comments-*"), key=lambda p: int(p.name.split("-")[1]))
        last = runs[-1] if runs else None
        go_on = last is not None and can_continue(last) and (read_json(last / "state.json") or {}).get("base")
        branch = pr["headRefName"]
        here = run("git", "branch", "--show-current", cwd=self.wt) == branch
        dirty = run("git", "status", "--porcelain", "--untracked-files=no", cwd=self.wt)
        if dirty and not (here and last):
            raise End(STOPPED, f"{self.wt} has changes that are not committed. Commit them or remove them")
        run_dir = last if go_on else folder / f"comments-{int(last.name.split('-')[1]) + 1 if last else 1}"
        self.spec_file, mode = run_dir / "issue.md", f"comments (PR #{self.number})"
        if go_on and here:
            self.open(run_dir, False, mode)
            return pr
        comments = pr_threads.read(self.repo, self.number, self.wt)
        if not comments["threads"] and not comments.get("review"):
            raise End(STOPPED, f"PR #{self.number} has no open review comment")
        if not here:
            run("gh", "pr", "checkout", self.number, cwd=self.wt)
        run("git", "fetch", "-q", "origin", branch, cwd=self.wt)
        there = run("git", "rev-parse", f"origin/{branch}", cwd=self.wt)
        ahead = run("git", "rev-list", f"origin/{branch}..HEAD", cwd=self.wt)
        if (ahead or dirty) and not last:
            raise End(STOPPED, f"the branch {branch} has commits that are not on GitHub. Push them or remove them")
        self.open(run_dir, True, mode)
        if ahead or dirty:  # of a comment run that was not clean: no reviewer accepted them
            start = run("git", "merge-base", there, "HEAD", cwd=self.wt)
            if kept := save_partial(self.wt, start, "earlier-comments"):
                self.state["old_branches"].append(kept)
        run("git", "merge", "-q", "--ff-only", there, cwd=self.wt)
        issue = re.search(r"Closes #(\d+)", pr["body"] or "")
        checked = "".join(f"\nThe full check of an earlier run of this PR: `{p}`" for p in stored_check.paths(self.common, self.number))
        self.spec_file.write_text(run("gh", "issue", "view", issue.group(1), "--json", "body", "-q", ".body", cwd=self.wt) if issue else (pr["body"] or "") + checked)
        write_json(run_dir / "comments.json", comments)
        self.state.save(base=self.head(), pr=self.number, url=pr["url"])
        return pr

    def run(self):
        pr = self.prepare()
        if not self.state.get("result"):
            text, k = Rounds(self.agents, self.wt, self.run_dir, self.state["base"], self.spec_file, comments=self.run_dir / "comments.json").run()
            self.state.save(result=text, proof_of=k, built=self.head())
        self.push()
        replied = self.state.setdefault("replied", [])
        for key, comment in pr_threads.newest([d for _, d in self.implementations()]).items():
            if key not in replied:
                pr_threads.answer(self.repo, self.number, comment, self.head()[:7], self.wt)
                replied.append(key)
                self.state.save()
        files = changed_files(self.wt, self.state["base"])
        if changes_code(files):
            review = read_json(self.run_dir / f"review-{self.state['proof_of']}.json") or {}
            stored_check.write(self.run_dir, review, True)
            images = [p for p in pr_body.screenshots(review) if Path(p).is_file()]
            self.edit_pr(self.number, lambda with_images: pr_body.replace_proof(pr["body"] or "", pr_body.proof(review, True, with_images)), images)
        if files:
            self.wait_for_checks(self.number)
        else:
            self.state.save(checks="checks: not checked (no new commit)")
        raise End(PR, "")


def how_it_ends(work):
    """Run work() and return its End, also after an error or a stop."""
    try:
        work()
    except End as e:
        return e
    except Stop as e:
        return End(FAILED, str(e))
    except KeyboardInterrupt:
        sessions.stop_all()
        return End(PAUSED, "you stopped the run. The agent that ran starts again at the next start")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("pr", nargs="?")
    p.add_argument("--tick", default="")
    p.add_argument("--wave", action="store_true")
    p.add_argument("--stop-file")
    p.add_argument("--on")
    a = p.parse_args()
    stopped = []

    def stopping():
        return bool(stopped) or bool(a.stop_file and Path(a.stop_file).exists())

    def first():
        stopped.append(True)
        print(terminal.fit("\nshipit stops when the running agent is done. Press Ctrl+C again to stop it now."), flush=True)

    def say(text):
        print(terminal.fit(f"{datetime.datetime.now():%H:%M:%S} {text}"), flush=True)

    ctrl_c.catch(first)
    build = None

    def work():
        nonlocal build
        wt = Path(run("git", "rev-parse", "--show-toplevel"))
        if subprocess.run(["gh", "auth", "status"], capture_output=True).returncode:
            raise End(STOPPED, "gh is not logged in. Run `gh auth login`")
        build = CommentBuild(wt, stopping, say, a.pr.lstrip("#")) if a.pr else ItemBuild(wt, stopping, say, [t.split("=", 1) for t in a.tick.split(",") if t], a.wave, a.on)
        build.run()

    end = how_it_ends(work)
    if build is None or build.state is None:  # nothing ran
        print(terminal.fit(f"shipit did not start: {end.reason}"))
        return 1
    build.finish(end)
    return 0 if end.state == PR else 1


if __name__ == "__main__":
    sys.exit(main())
