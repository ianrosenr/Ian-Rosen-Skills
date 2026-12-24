"""Prepares a planning session that the owner starts: `irs implementme [T-n]`. It chooses the item, makes the branch, and gives the input of the session.

A folder with an IMPLEMENTME.md that has open Questions -> the session only asks them (mode planner-answer).
"""

import json
import re
from pathlib import Path

import settings
from agent_input import message
from contracts import ROOT
from implementme_md import questions_none
from plan_input import plan_input
from plan_md import parse_plan
from shell import common_dir, run, stop
from worktrees import make_branch


def parse(words):
    """(T-n or None, the path of a plan.md in another repo or None, {setting: new value})."""
    tid = next((w.upper() for w in words if re.fullmatch(r"[Tt]-\d+", w)), None)
    plan = next((Path(w[5:]).expanduser().resolve() for w in words if w.startswith("plan=")), None)
    pr, new = settings.parse([w for w in words if not re.fullmatch(r"[Tt]-\d+|plan=.*", w)])
    if pr:
        stop("irs implementme takes an item (T-n), not a PR number")
    return tid, plan, new


def update_main(wt):
    if dirty := run("git", "status", "--porcelain", "--untracked-files=no", cwd=wt):
        stop(f"{wt} has changes that are not committed. Commit them or remove them first:\n{dirty}")
    run("git", "checkout", "-q", "main", cwd=wt)
    run("git", "pull", "-q", "--ff-only", cwd=wt)
    run("git", "fetch", "-q", "--prune", cwd=wt)


def choose(plan, tid, open_prs):
    """The item to plan. Stop when it cannot be planned now."""
    chunks = parse_plan(plan)
    items = {i["id"]: i for c in chunks for i in c["items"]}
    pr_of = lambda t: next((p["number"] for p in open_prs if p["headRefName"].startswith(f"t-{t[2:]}-")), None)  # noqa: E731
    if tid and tid not in items:
        stop(f"{tid} is not in plan.md")
    if tid and items[tid]["done"]:
        stop(f"{tid} is already checked in plan.md")
    ready = next((c for c in chunks if c["status"] == "ready"), None)
    tid = tid or next((i["id"] for i in (ready or {"items": []})["items"] if not i["done"] and not i["owner"] and not pr_of(i["id"])), None)
    if not tid:
        stop("no item is left to plan. Run `irs grill`, `irs architecture` or `irs ready` for the next chunk")
    for t in (tid, *(d for d in items[tid]["deps"] if not items.get(d, {}).get("done"))):
        if number := pr_of(t):
            stop(f"Review and merge PR #{number} of {t} first")
    return tid


def prepare(cwd, words):
    """(mode, the input text, the added rules, the first message)."""
    wt = Path(run("git", "rev-parse", "--show-toplevel", cwd=cwd))
    tid, plan, new = parse(words)
    common = common_dir(wt)
    settings.write(common_dir(plan.parent) if plan else common, new)
    file = wt / "IMPLEMENTME.md"
    text = file.read_text() if file.exists() else ""
    m = re.match(r"# (T-\d+):", text)
    if text and tid and m and m[1] != tid:
        stop(f"{file} is the plan of {m[1]}. Build it, or remove it, before you plan {tid}")
    tid = tid or (m and m[1])
    run_dir = lambda: common / "shipit" / tid  # noqa: E731
    if text and not questions_none(text):
        run_dir().mkdir(parents=True, exist_ok=True)
        now = settings.read(common_dir(plan.parent) if plan else common)
        line = next((x[2:] for x in text.splitlines() if x.startswith("> ")), tid)
        check = f"python3 {ROOT / 'skills' / 'shipit' / 'plan_check.py'}" + (f" --plan {plan}" if plan else "")
        main = common.parent if common != (wt / ".git").resolve() else wt
        return "planner-answer", message(item=line, file=file, **{"question tiers": f"edge-cases {now['edge-cases']}, flow {now['flow']}"}, skills=ROOT / "skills", check=check,
                                         **{"notes file": run_dir() / "plan-notes.json", "next": f"in {main.parent / plan.parent.parent.name.removesuffix('-worktrees') if plan else main}: shipit"}), (), f"Ask me the questions of {tid}."
    in_worktree = common != (wt / ".git").resolve()
    if not text and not in_worktree:
        update_main(wt)
    if not text:
        open_prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefName", cwd=wt) or "[]")
        tid = choose((plan or wt / "plan.md").read_text(), tid, open_prs)
        if old := run("git", "branch", "--list", f"t-{tid[2:]}-*", "--format=%(refname:short)", cwd=wt):
            if run("git", "branch", "--show-current", cwd=wt) not in old.split():
                stop(f"the branch {old.split()[0]} exists. It can have work of an earlier build. Look at it, then delete it with: git branch -D {old.split()[0]}")
    plan_text = (plan or wt / "plan.md").read_text()
    if not run("git", "branch", "--show-current", cwd=wt).startswith(f"t-{tid[2:]}-"):
        make_branch(wt, tid, next(i["line"] for c in parse_plan(plan_text) for i in c["items"] if i["id"] == tid))
    run_dir().mkdir(parents=True, exist_ok=True)
    plan_repo = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=plan.parent) if plan else None
    built = bool(re.search(r"(?m)^issue: #\d", text))
    given, added = plan_input("planner-hand", wt, tid, run_dir(), plan and plan.parent, plan_repo, earlier=text, retro=built)
    return "planner-hand", given, added, f"Plan {tid}."
