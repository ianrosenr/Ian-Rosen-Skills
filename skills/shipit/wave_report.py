"""The end of a wave in the terminal: what is done, what the owner does next, and what waits. Pure text."""

import re
import shlex

from terminal import BOLD, DIM, GREEN, YELLOW, Page

DONE = ("merged", "plan merged", "docs merged", "merged in")
WAITS = ("held", "planned", "waiting", "plan PR, checks run")  # they start when the PRs under "Your turn" are merged
# state of an item -> what the owner does. The order is the order in the terminal. An empty text: nothing to do.
NEXT = {
    "PR": "Review the PR.",
    "PR open": "Review the PR.",
    "PR, no CI": "Review the PR. No test checks this change: the repo has no CI.",
    "PR, CI not done": "Review the PR. Its checks still run.",
    "PR, CI failed": "A check failed. Open its link and run it again (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. It fails again -> name the failure in a review comment on the PR, then `/irs:shipit <PR#>`.",
    "PR, conflict": "The PR has a conflict with main. The app shipit home corrects it by itself in some minutes, and asks you only when you must decide. It does not run -> type `irs home`.",
    "plan PR": "Repair the reason below, or review and merge the plan PR yourself.",
    "no plan PR": "Run the command below. The next run merges the PR.",
    "docs PR": "Repair the reason below, or review and merge the PR yourself.",
    "needs you": "Do the step below. The next run builds the item.",
    "approve plan": "Read the plan below. The next run builds it.",
    "andon": "An agent has a question. Do the step below.",
    "not clean": "The item has no PR. Do the step below.",
    "failing": "The implementer could not finish. Do the step below.",
    "stopped": "The build stopped. Do the step below.",
    "failed": "An error stopped it. Do the step below. It gives none -> repair the cause. The next run continues.",
    "paused": "It stopped before its end. Look at the reason below. The next run continues.",
    "blocked": "Correct the `after:` mark below with `/irs:architecture`.",
    "no clone": "Run the command below.",
    "not checked": "The PR is merged, but plan.md does not show it. Check the item in plan.md with a small PR before the next run.",
    "PR closed": "You closed the PR without a merge. The next run builds the item again from zero. You do not want the item -> remove it from plan.md.",
    "owner task": "Only you can do this.",
    "old plan branch": "You need nothing from the branch -> run the command below. Else do nothing.",
    **dict.fromkeys(DONE + WAITS, ""),
}
REVIEW = ("PR", "PR open", "PR, no CI", "PR, CI not done")  # states that get the steps of a review
HELD = re.compile(r"(?:\| |^#\d+: )on hold: ")  # the words of holds.said() in a detail
PLACE = re.compile(r" \([^()]*[/.][^()]*\)$")  # the file at the end of a reason
PULL = re.compile(r"https://\S+?/([\w.-]+/[\w.-]+)/pull/(\d+)")


def kind(state):
    return "merged in" if state.startswith("merged in ") else state


def next_step(state):
    return NEXT.get(kind(state))


def first_sentence(text):
    return text.split(". ")[0].rstrip(".")


def to_check(why, gaps=()):
    """What the owner looks at in a PR, as one line. why: the list of automerge.reasons. gaps: automerge.proof_gaps. The files are in wave.log and in the PR."""
    asks, proof = "the reviewer asks for you: ", "not fully proven: "
    facts = list(dict.fromkeys(PLACE.sub("", r) for r in why if not r.startswith((asks, proof))))
    said = ["; ".join(part for part in r.removeprefix(asks).removeprefix("critical: ").split("; ") if PLACE.sub("", part) not in facts) for r in why if r.startswith(asks)]  # the reviewer often repeats the critical list
    return "; ".join([*(first_sentence(x) for x in said if x), *facts, *([f"{len(gaps)} result{'' if len(gaps) == 1 else 's'} with no full proof"] if gaps else [])])


def test_commands(gaps):
    """The commands of the reviewer for the results that only the owner can test."""
    return list(dict.fromkeys(command for *_, command in gaps if command))


def test_script(url, gaps, folder):
    """The script that runs those commands in a copy of the repo: the main folder can have work that is not committed."""
    number, copy = PULL.search(url)[2], shlex.quote(f"{folder}-worktrees/review-{PULL.search(url)[2]}")
    main = shlex.quote(folder)
    return f"""#!/bin/zsh
# Tests PR {number} in a copy of the repo, then deletes the copy. shipit wrote this file. The test commands are from the reviewer.
cd {main} || exit 1
git worktree remove --force {copy} 2>/dev/null
git fetch -q origin pull/{number}/head && git worktree add -q --detach {copy} FETCH_HEAD || exit 1
cleanup() {{ cd {main} && git worktree remove --force {copy} }}
trap cleanup EXIT
cd {copy}
failed=0
{chr(10).join(f"print -r -- {shlex.quote(chr(10) + '> ' + c)}{chr(10)}{c} || failed=1" for c in test_commands(gaps))}
[[ $failed = 0 ]] && print "\\nAll tests passed." || print "\\nA test failed. Read the text above."
exit $failed
"""


def task_steps(s, repo):
    """The steps of a task that only the owner can do. The last one checks it in plan.md."""
    steps = [(x["do"], x["link"], x["commands"], x["see"]) for x in s.get("guide", {}).get("steps", [])]
    return [*steps, (f"Check the task in plan.md. Open the link and find `{s['item']}:`. Change `- [ ]` to `- [x]` at the start of that line. Click \"Commit changes\", select \"Create a new branch\", "
                     "then click \"Propose changes\" and \"Create pull request\". Merge that PR.", f"https://github.com/{repo}/edit/main/plan.md", [])]


def add_steps(page, steps):
    """Each step has a number, its link and its commands."""
    for i, (text, link, commands, *see) in enumerate(steps, 1):
        mark = f"{i}. "
        page.gap()
        page.add(text, mark)
        inner = " " * len(mark)
        for exact in [*([link] if link else []), *commands]:
            page.exact(exact, inner)
        if see and see[0]:
            page.add(f"You see: {see[0]}", inner)


def guide_text(s, title, repo):
    """The file with all steps of one owner task. No color: `less` shows it."""
    page, guide = Page(90, False), s["guide"]
    page.add(f"{title} ({s['item']})")
    page.rule()
    for label, key in (("Why", "why"), ("Time", "time"), ("Cost", "cost")):
        if guide.get(key):
            page.add(f"{label}: {guide[key]}")
    if guide.get("not_checked"):
        page.gap()
        page.add("Not confirmed, so look at these before you start:")
        for text in guide["not_checked"]:
            page.add(text, "- ")
    add_steps(page, task_steps(s, repo))
    return page.text() + "\n"


def render(out, again, chunk_reports=(), width=90, color=False, talk=""):
    """The text for the owner. It must fit on one screen: the details are in the PR, in wave.log and in the files that it names.
    out: the summary of wave.run_wave. again: the command that starts shipit. talk: the command that opens the app (home/)."""
    items, titles, page = out["items"], out.get("titles", {}), Page(width, color)
    name = lambda tid: titles.get(tid) or tid  # noqa: E731
    pad = "     "

    def add_pr(s, url):
        repo, pr = PULL.search(url).groups()
        page.exact(url, pad)
        if s.get("why"):
            page.add(f"Check: {to_check(s['why'], s.get('gaps', ()))}", pad)
        elif " | " in s["detail"]:
            page.add(s["detail"].split(" | ", 1)[1], pad)
        if s.get("test"):
            page.add("Test it first:", pad)
            page.exact(s["test"], pad)
        page.add("Good? Merge it:", pad)
        page.exact(f"gh pr merge {pr} --squash" + ("" if repo == out.get("repo") and not again.startswith("cd ") else f" --repo {repo}"), pad)

    def add_task(s):
        if guide := s.get("guide"):
            page.add(f"{first_sentence(guide['time'])}. Its {len(task_steps(s, ''))} steps (q closes them):", pad)
            page.exact(f"less {s['file']}", pad)
        else:
            page.add(f"shipit could not write its steps. The next run tries again. Its text is in plan.md ({s['item']}).", pad)

    done = [s for s in items if kind(s["state"]) in DONE]
    waits = [s for s in items if s["state"] in WAITS]
    yours = [s for s in items if s not in done and s not in waits]
    order = list(NEXT)
    yours.sort(key=lambda s: order.index(s["state"]) if s["state"] in NEXT else len(order))
    usd = sum(session.get("usd") or 0 for s in items for session in s.get("sessions", {}).values())
    page.gap()
    page.rule()
    page.add(f"The run ended: {len(done)} done, {len(yours)} for you, {len(waits)} waiting. Cost: ${usd:.2f}", style=BOLD)
    page.rule()

    if done or chunk_reports:
        page.heading("DONE", GREEN)
        for s in done:
            page.add(name(s["item"]), "  ✓ ")
            if s["state"] not in ("merged", "plan merged", "docs merged"):
                page.add(s["detail"], "    ")
        for path in chunk_reports:
            page.add(f"chunk report: {path}", "  ✓ ")
    if waits:
        page.heading("STARTS AFTER YOU MERGE", DIM)
        for s in waits:
            page.add(name(s["item"]), "  · ")
    if yours:  # last, so it is next to the prompt
        page.heading("YOUR TURN", YELLOW)
        for n, s in enumerate(yours, 1):
            if n > 1:
                page.gap()
            page.add(name(s["item"]), f"  {n}. ", style=BOLD)
            held = HELD.search(s["detail"])
            if s["state"] not in ("PR", "PR open", "owner task") and not held:
                page.add(next_step(s["state"]) or s["state"], pad)
            pull = PULL.search(s["detail"])
            if s["state"] == "owner task":
                add_task(s)
            elif held and pull:  # never a command that merges it
                page.exact(pull[0], pad)
                page.add(f"On hold: {s['detail'][held.end():]}", pad)
                page.add("Do not merge it. End the hold first: the card in shipit home has the button.", pad)
            elif s["state"] in REVIEW and pull:
                add_pr(s, pull[0])
            else:
                for part in s["detail"].split(" | "):
                    page.add(part, pad)
        others = sorted({p[1] for s in yours if s["state"] in REVIEW and (p := PULL.search(s["detail"])) and p[1] != out.get("repo")})
        if any(s["state"] in REVIEW for s in yours):
            page.heading("IS A PR NOT GOOD?", DIM)
            page.add("Write a comment on the line in GitHub (\"Files changed\", then +). Then the agents correct it:", "  ")
            page.exact(f"{again} <PR number>", "  ")
            for repo in others:  # the comments of a PR are answered in the folder of its repo
                page.add(f"A PR of {repo.split('/')[1]}: run it in the folder of that repo.", "  ")
    if not items:
        page.gap()
        page.add("No item can start, and no PR waits for you. The start of this run says what you can do now.")
    if yours and talk:
        page.heading("TALK ABOUT IT", DIM)
        page.add("This opens a window. Each item above has its own chat there:", "  ")
        page.exact(talk, "  ")
    page.heading("AFTER THAT" if yours else "RUN SHIPIT AGAIN", YELLOW)
    page.exact(again, "  ")
    return page.text()
