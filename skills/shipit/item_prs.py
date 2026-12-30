"""Keeps the open PR of an item up to date with main, and merges it when automerge.py finds no reason for the owner."""

import json

import automerge
import drafts
import holds
from failure_report import fact
from plan_md import plan_checks
from run_record import result
from shell import Stop, run
from worktrees import update_branch


class ItemPrs:
    """What one run knows about the PRs of its items."""

    def __init__(self, top, common, worktrees):
        self.top, self.common, self.worktrees = top, common, worktrees
        self.conflicts, self.verdicts, self.refused = {}, {}, {}  # item -> (its commits, the result)
        self.why = {}  # item -> the reasons for a review by the owner, as a list
        self.gaps = {}  # item -> the results with no full proof (automerge.proof_gaps)
        self.alone = set()  # the items that this run merged

    def care(self, tid, pr, run_dir, can_check, merged_one):
        """Keep the open PR of an item up to date with main, then decide who merges it. Return (new state or None, note, merged now, waits for GitHub).
        "Waits for GitHub": shipit can still move this PR without the owner (checks, an update, a merge), so the run does not end yet."""
        branch, number = pr["headRefName"], str(pr["number"])
        head, main = (automerge.git(self.top, "rev-parse", "-q", "--verify", f"origin/{b}") for b in (branch, "main"))
        if not head:
            return None, "", False, False  # merged or deleted since the list was read, or a branch of a fork: nothing for shipit to do
        head, main = head.strip(), main.strip()
        if automerge.git(self.top, "merge-base", "--is-ancestor", main, head) is None:
            if f"branch refs/heads/{branch}\n" in run("git", "worktree", "list", "--porcelain", cwd=self.top) + "\n":
                return None, "behind main. A folder on this Mac uses its branch, so shipit does not update it", False, False
            if self.conflicts.get(tid, ("",))[0] != (head, main):
                try:
                    problem = update_branch(self.top, self.worktrees / f"update-{tid}", branch)
                except Stop as e:  # for example no network: the next look tries again, 3 times at most
                    self.refused[tid] = [x for x in self.refused.get(tid, []) if x == (head, main)] + [(head, main)]
                    if len(self.refused[tid]) < 3:
                        return None, f"not updated with main yet: {e}", False, True
                    problem = f"shipit cannot update the branch: {e}"
                if not problem:
                    return None, "updated with main; its checks run again", False, True
                self.conflicts[tid] = ((head, main), problem)
            return "PR, conflict", self.conflicts[tid][1], False, False
        if not automerge.git(self.top, "ls-tree", "--name-only", "origin/main", ".github/workflows/"):
            return None, "you review it: the repo has no checks", False, False
        target = {"number": pr["number"], "branch": branch, "item": tid}
        if hold := holds.find(self.common, **target):  # before the kept verdicts: a hold can come after one
            return "PR", holds.said(hold), False, False
        live = not (self.common / "irs-owner-merges").exists()
        key = (head, main, live)
        if self.verdicts.get(tid, ("",))[0] == key:
            return self.verdicts[tid][1]
        fields = "number,headRefOid,baseRefName,isDraft,mergeStateStatus,statusCheckRollup,labels,reviews,comments"
        facts = json.loads(run("gh", "pr", "view", number, "--json", fields, cwd=self.top))
        ci = automerge.ci_state(facts["statusCheckRollup"])
        if facts["headRefOid"] != head or ci == "pending" or facts["mergeStateStatus"] == "UNKNOWN":
            return None, "", False, True  # not known yet: the next look asks again
        if facts["isDraft"] and drafts.can_promote(self.top, self.common, int(number), facts):
            # The checks ended after the start of this look, or `gh pr ready` failed: the next look marks it ready. 3 times at most.
            self.refused[tid] = [x for x in self.refused.get(tid, []) if x == ("ready", head)] + [("ready", head)]
            if len(self.refused[tid]) < 3:
                return None, "shipit marks it ready at the next look", False, True
        before, after = (run("git", "show", f"{ref}:plan.md", cwd=self.top) for ref in ("origin/main", head))
        checked = plan_checks(before, after)
        report = run_dir / "report.md"  # a build from before result.json has only its report
        ended = result(run_dir).get("result") or (fact(report.read_text(), "result") if report.exists() else "")
        why = automerge.reasons(self.top, facts, run_dir, ended, checked is not None and tid in checked and checked <= can_check)
        self.why[tid], self.gaps[tid] = why, automerge.proof_gaps(automerge.last_review(run_dir))
        if why:
            verdict = ("PR, CI failed" if ci == "failed" else "PR", f"you review it: {'; '.join(why)}", False, False)
            if facts["isDraft"] or ci == "pass" and (facts["mergeStateStatus"] != "CLEAN" or facts["labels"]):
                return verdict  # GitHub or the owner can change this with no new commit, so the next look asks again
        elif live and merged_one:
            return None, "shipit merges it after the other merge", False, True  # it needs the newest main first
        else:
            reason = automerge.last_review(run_dir)["owner_review"]["reason"]
            text = f"shipit {'merges' if live else 'would merge'} this PR without your review. All checks of `automerge.py` pass for {head}. The reviewer: {reason}"
            run("git", "fetch", "-q", "origin", cwd=self.top)
            if run("git", "rev-parse", "origin/main", cwd=self.top) != main:
                return None, "", False, True  # the owner merged another PR a moment ago: the next look updates this one first
            if not any(head in c.get("body", "") for c in facts["comments"]):
                run("gh", "pr", "comment", number, "--body", f"{automerge.MARK}\n{text}", cwd=self.top)
            if not live:
                verdict = ("PR", "shipit would merge it without your review (auto-merge is off)", False, False)
            else:
                if (self.common / "irs-owner-merges").exists():
                    return None, "", False, True  # the owner turned it off a moment ago
                if hold := holds.find(self.common, **target):  # it came a moment ago
                    return "PR", holds.said(hold), False, False
                try:
                    run("gh", "pr", "merge", number, "--squash", "--match-head-commit", head, cwd=self.top)
                except Stop as e:
                    self.refused[tid] = [x for x in self.refused.get(tid, []) if x == key] + [key]
                    if len(self.refused[tid]) < 3:
                        return None, f"not merged yet, shipit tries again: {e}", False, True
                    verdict = (None, f"you review it: {e}", False, False)
                else:
                    self.alone.add(tid)
                    run("gh", "label", "create", "merged-alone", "--description", "shipit merged this PR without a review by the owner", "--force", cwd=self.top, check=False)
                    run("gh", "pr", "edit", number, "--add-label", "merged-alone", cwd=self.top, check=False)
                    return None, "merged by shipit", True, True
        self.verdicts[tid] = (key, verdict)
        return verdict
