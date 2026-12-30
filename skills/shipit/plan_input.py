"""Makes the input of a planning session: the project files whole, and the facts of the item that a script can find."""

import json
import re

import settings
from agent_input import block, message
from contracts import MODES, ROOT
from plan_md import parse_plan
from repo_checks import commands
from repo_tests import named
from shell import common_dir, run

FILES = ("plan.md", "docs/decisions.md", "docs/hosting.md", "docs/outside-systems.md")


def find(plan, tid):
    """(chunk, item) of plan.md, or (None, None)."""
    return next(((c, i) for c in parse_plan(plan) for i in c["items"] if i["id"] == tid), (None, None))


def short_name(line):
    """`Read stored items` of `- [ ] T-9: Read stored items: an endpoint ...`"""
    return re.sub(r"^- \[.\] T-\d+: ", "", line).split(":", 1)[0].split(" (", 1)[0].strip()


def is_page_item(line):
    return "architecture page" in short_name(line).lower()


def head(tid, chunk, line, wt, version, issue, plan_repo):
    """The first lines of IMPLEMENTME.md. The session changes only the title."""
    agents = wt / "AGENTS.md"
    rules = agents.read_text() if agents.exists() else ""
    name = named(rules, "Test command")
    tests = [name] if name else [c for folder, c in commands(rules, "") if folder == "." and "test" in c]
    test_cmd = "docs/architecture/build.sh" if is_page_item(line) else tests[0] if tests else "<the test command of this repo>"
    rows = [f"# {tid}: {short_name(line)}", f"chunk: {chunk['n']} | test_cmd: `{test_cmd}` | implementme: {version}", f"issue: {issue}"]
    return "\n".join([*rows, *([f"plan: {plan_repo}"] if plan_repo else []), "", f"> {line}"])


def pr_rows(prs):
    return "\n".join(f"- #{p['number']} {p['headRefName']}: {p['title']} | files: {', '.join(f['path'] for f in p.get('files') or [])}" for p in prs) or "- none"


def pr_summary(body):
    return (body or "").split("## Summary", 1)[-1].split("\n## ", 1)[0].strip()


def page_facts(wt, plan_dir, chunk):
    """What the page item needs of its chunk: the merged PRs and the ADRs."""
    ids = [i["id"] for i in chunk["items"]]
    prs = json.loads(run("gh", "pr", "list", "--state", "merged", "--limit", "100", "--json", "number,title,body,files", cwd=wt, check=False) or "[]")
    rows = [f"- #{p['number']} {p['title']} | {pr_summary(p.get('body'))} | files: {', '.join(f['path'] for f in p.get('files') or [])}" for p in prs if p["title"].split(":")[0] in ids]
    names = "|".join([str(chunk["n"]), *ids])
    adrs = [f"- {p.relative_to(plan_dir)}" for p in sorted((plan_dir / "docs" / "adr").glob("*.md")) if re.search(rf"(?m)^- chunk: ({names})\b", p.read_text())]
    return [block("chunk PRs", "\n".join(rows) or "- none"), block("chunk ADRs", "\n".join(adrs) or "- none")]


def plan_input(mode, wt, tid, run_dir, plan_dir=None, plan_repo=None, needed=None, earlier="", changed="", retro=False):
    """(the text, the added rules) for one planning session.
    plan_dir, plan_repo: the folder and the name of the plan repo, when the item is built in another repo. needed: the open PR that this folder is on.
    earlier: the text of an earlier plan. changed: what changed after it. retro: that plan was already built."""
    home = plan_dir or wt
    plan = (home / "plan.md").read_text()
    chunk, item = find(plan, tid)
    line, now = item["line"], settings.read(common_dir(home))
    approve, hand = now["approve-plans"] == "on", mode == "planner-hand"
    issue = re.search(r"(?m)^issue: (#\d+)", earlier)
    facts = [
        ("planner-other-repo", plan_repo, lambda: []),
        ("planner-again", earlier and not retro, lambda: [block("earlier plan", earlier), block("changed since", changed or "- not known")]),
        ("planner-retro", retro, lambda: [block("earlier plan", earlier)]),
        ("planner-open-pr", needed, lambda: [block("needed PR", f"#{needed['number']} {needed['title']}\n{pr_summary(needed.get('body'))}\nfiles: {', '.join(f['path'] for f in needed.get('files') or [])}")]),
        ("planner-page-item", is_page_item(line), lambda: page_facts(wt, home, chunk)),
        ("planner-rests-on", "(rests on " in line, lambda: []),
        ("planner-learn", now["learn"] == "on" and (hand or approve), lambda: []),
    ]
    on = [(name, blocks()) for name, true, blocks in facts if true]
    prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefName,title,files", cwd=wt, check=False) or "[]")
    texts = [block("AGENTS.md", (wt / "AGENTS.md").read_text())] if (wt / "AGENTS.md").exists() else []
    if plan_repo and (home / "AGENTS.md").exists():
        texts.append(block("AGENTS.md of the plan repo", (home / "AGENTS.md").read_text()))
    texts += [block(name, (home / name).read_text()) for name in FILES if (home / name).exists()]
    check = f"python3 {ROOT / 'skills' / 'shipit' / 'plan_check.py'}" + (f" --plan {home / 'plan.md'}" if plan_repo else "")
    branch = run("git", "branch", "--show-current", cwd=wt)
    text = message(
        *texts, *(b for _, blocks in on for b in blocks),
        block("item", line), block("head", head(tid, chunk, line, wt, MODES[mode]["version"], issue[1] if issue else "none", plan_repo)),
        block("open PRs", pr_rows(prs)), block("recent commits", run("git", "log", "-20", "--format=- %s", cwd=wt)),
        **{"question tiers": f"edge-cases {now['edge-cases']}, flow {now['flow']}"}, start=run("git", "rev-parse", "HEAD", cwd=wt) + (f" on branch {branch}" if branch else ""),
        **({"plan repo": f"{plan_repo}, folder {home}"} if plan_repo else {}), skills=ROOT / "skills", scratch="$TMPDIR", check=check,
        **({"learn": now["learn"], "notes file": run_dir / "plan-notes.json"} if hand else {}),
        **({"learn file": run_dir / "LEARN-PLAN.md"} if any(name == "planner-learn" for name, _ in on) else {}))
    return text, [name for name, _ in on]
