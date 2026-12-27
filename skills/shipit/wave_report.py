"""The end of a wave in the terminal: what is done, what the owner does next, and what waits. Pure text."""

import re
import shlex
import textwrap

DONE = ("merged", "plan merged", "docs merged", "merged in")
WAITS = ("held", "planned", "waiting", "plan PR, checks run")  # they start when the PRs under "Your turn" are merged
# state of an item -> what the owner does. The order is the order in the terminal. An empty text: nothing to do.
NEXT = {
    "PR": "Review these PRs and merge them. Any order is OK.",
    "PR open": "Review these PRs and merge them. They are from an earlier run.",
    "PR, no CI": "Read the diff yourself, then merge. The repo has no CI, so no test checks this change.",
    "PR, CI not done": "Wait for the checks on GitHub, then review and merge.",
    "PR, CI failed": "A check failed. Open its link and run it again (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. It fails again -> name the failure in a review comment on the PR, then `/irs:shipit <PR#>`.",
    "PR, conflict": "The PR has a conflict with main. Open a Claude session in the main folder. Ask it to merge main into the branch below. Read the result: no reviewer checks it.",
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
    "owner task": "Only you can do these tasks.",
    "old plan branch": "You need nothing from the branch -> run the command below. Else do nothing.",
    **dict.fromkeys(DONE + WAITS, ""),
}
REVIEW = ("PR", "PR open", "PR, no CI", "PR, CI not done")  # states that get the steps of a review
PULL = re.compile(r"https://\S+?/([\w.-]+/[\w.-]+)/pull/(\d+)")
BOLD, DIM, GREEN, YELLOW, CYAN = "1", "2", "32", "33", "36"
# A line break in a command breaks its copy, so these stay in one piece.
COMMAND = re.compile(r"`[^`]+`|git worktree remove --force \S+|git branch -D \S+|git push -u .*? --fill|gh repo clone \S+ [^\s;]+|/irs:\w+(?: T-\d+)?(?: plan=\S+)?")


def kind(state):
    return "merged in" if state.startswith("merged in ") else state


def next_step(state):
    return NEXT.get(kind(state))


def review_reasons(why, gaps=()):
    """The reasons for a review by the owner, as short lines. why: the list of automerge.reasons. gaps: automerge.proof_gaps."""
    asks, proof = "the reviewer asks for you: ", re.compile(r"not fully proven: Done when (\d+)\b")
    unproven = {}  # why there is no full proof -> the numbers of the results
    for item, cause, _ in gaps:
        m = re.match(r"Done when (\d+)\b", item)
        unproven.setdefault(cause, []).append(m[1] if m else item)
    facts = [r for r in why if not proof.match(r) and not r.startswith(asks)]
    said = [r.removeprefix(asks).removeprefix("critical: ") for r in why if r.startswith(asks)]
    said = [r for r in said if not all(part in facts for part in r.split("; "))]  # the reviewer often repeats the critical list
    return [f"the reviewer: {r}" for r in said] + facts + [f"no full proof for \"Done when\" {', '.join(numbers)}: {cause}" for cause, numbers in unproven.items()]


def review_steps(url, again, gaps=(), folder=""):
    """The steps of a review: (text, link, commands) for each one."""
    repo, number = PULL.search(url).groups()
    tests = list(dict.fromkeys(command for *_, command in gaps if command))
    main, copy = shlex.quote(folder), shlex.quote(f"{folder}-worktrees/review-{number}")  # a copy: the main folder can have work that is not committed
    return [
        ("Open the PR. Read \"Summary\" (what changed) and \"Proof\" (what the reviewer ran, with screenshots of a page).", url, []),
        ("Open the changed code. Look first at the files in the list above. Does each change do what the summary says, and nothing else?", f"{url}/files", []),
        *([("Some results have no proof, because only you can test them. Run these commands. They use a copy of the repo, so your own folder does not change. The last one deletes the copy.", "",
            [f"cd {main} && git fetch origin pull/{number}/head && git worktree add --detach {copy} FETCH_HEAD", f"cd {copy}", *tests, f"cd {main} && git worktree remove --force {copy}"])] if tests else
          [("Some results have no full proof (the list above). Open \"Proof\" in the PR. Test each of them yourself, or accept the risk.", "", [])] if gaps else []),
        ("All is good -> merge it. Run this, or click \"Squash and merge\" on the PR page:", "", [f"gh pr merge {number} --squash --repo {repo}"]),
        ("Something is wrong -> do not merge. On the page of the changed code, click the + next to the line, write what is wrong, and submit it. Then run this, and the agents correct it:", "", [f"{again} {number}"]),
    ]


def task_steps(s, repo):
    """The steps of a task that only the owner can do. The last one checks it in plan.md."""
    steps = [(x["do"], x["link"], x["commands"], x["see"]) for x in s.get("guide", {}).get("steps", [])]
    return [*steps, (f"Check the task in plan.md. Open the link and find `{s['item']}:`. Change `- [ ]` to `- [x]` at the start of that line. Click \"Commit changes\", select \"Create a new branch\", "
                     "then click \"Propose changes\" and \"Create pull request\". Merge that PR.", f"https://github.com/{repo}/edit/main/plan.md", [])]


def render(out, again, chunk_reports=(), width=100, color=False):
    """The text for the owner. out: the summary of wave.run_wave. again: the command that starts shipit."""
    items, titles, lines = out["items"], out.get("titles", {}), []

    def add(text, first="", rest=None, style=""):
        """Add one paragraph. first: the start of its first line. rest: the start of its other lines."""
        rest = " " * len(first) if rest is None else rest
        text = COMMAND.sub(lambda m: m[0].replace(" ", "\0"), text)
        wrapped = textwrap.wrap(text, width, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)
        lines.extend(paint(line.replace("\0", " "), style) for line in wrapped)

    def paint(text, style):
        return f"\033[{style}m{text}\033[0m" if color and style else text

    def heading(text, style):
        lines.extend(["", paint(text, f"{BOLD};{style}")])

    def name(tid):
        return f"{titles[tid]} ({tid})" if titles.get(tid) else tid

    def add_steps(steps, number, pad):
        """Each step has a number, its link and its commands. A link and a command are never cut, so the owner can click and copy them."""
        for i, (text, link, commands, *see) in enumerate(steps, 1):
            mark = f"{pad}{number}.{i} "
            lines.append("")
            add(text, mark)
            inner = " " * len(mark)
            lines.extend(paint(f"{inner}{x}", CYAN) for x in [*([link] if link else []), *(row for c in commands for row in c.splitlines())])
            if see and see[0]:
                add(f"You see: {see[0]}", inner)

    def add_task(s, number, pad):
        guide = s.get("guide", {})
        for label, key in (("Why", "why"), ("Time", "time"), ("Cost", "cost")):
            if guide.get(key):
                add(f"{label}: {guide[key]}", pad)
        if not guide:
            what, _, done = re.sub(r"^- \[.\] T-\d+: ", "", s.get("line", "")).partition(" | done: ")
            add("shipit could not write the steps of this task. The next run tries again. This is the text of plan.md:", pad)
            for text in (what, f"Done when: {done}" if done else ""):
                add(text, pad)
        if guide.get("not_checked"):
            add("Not confirmed, so look at these before you start:", pad)
            for text in guide["not_checked"]:
                add(text, f"{pad}- ")
        add_steps(task_steps(s, out.get("repo", "")), number, pad)

    def add_item(s, mark):
        add(name(s["item"]), mark, style=BOLD)
        pad = " " * len(mark)
        for part in s["detail"].split(" | ") if s["state"] != "owner task" else []:
            if s.get("why") and part.startswith("you review it: "):
                add("Why you review it:", pad)
                for reason in review_reasons(s["why"], s.get("gaps", ())):
                    add(reason, f"{pad}- ")
            else:
                add(part, pad)

    done = [s for s in items if kind(s["state"]) in DONE]
    waits = [s for s in items if s["state"] in WAITS]
    yours = [s for s in items if s not in done and s not in waits]
    usd = sum(session.get("usd") or 0 for s in items for session in s.get("sessions", {}).values())
    lines += ["", paint("─" * width, DIM)]
    add(f"The run ended: {len(done)} done, {len(yours)} for you, {len(waits)} waiting. Cost of this run: ${usd:.2f}", style=BOLD)
    lines.append(paint("─" * width, DIM))

    if done or chunk_reports:
        heading("DONE", GREEN)
        for s in done:
            add_item(s, "  ✓ ")
        for path in chunk_reports:
            add(f"chunk report: {path}", "  ✓ ")
    order = list(NEXT)
    yours.sort(key=lambda s: order.index(s["state"]) if s["state"] in NEXT else len(order))
    number = {s["item"]: n for n, s in enumerate(yours, 1)}
    if waits:
        heading("WAITING (nothing to do here)", DIM)
        for s in waits:
            first = next((t for t in re.findall(r"\bT-\d+\b", s["detail"]) if t in number), None)
            pull = first and PULL.search(yours[number[first] - 1]["detail"])
            if pull:
                add_item({**s, "detail": f"It starts after you merge step {number[first]} below, {name(first)}: | {pull[0]}"}, "  · ")
            else:
                add_item(s, "  · ")
    if yours:  # last, so it is next to the prompt
        heading("YOUR TURN", YELLOW)
        before = None
        for n, s in enumerate(yours, 1):
            if s["state"] != before:
                lines += [""] if before else []
                add(next_step(s["state"]) or s["state"], "  ")
                before = s["state"]
            lines.append("")
            mark = f"  {n}. "
            add_item(s, mark)
            if s["state"] == "owner task":
                add_task(s, n, " " * len(mark))
            elif s["state"] in REVIEW and (pull := PULL.search(s["detail"])):
                add_steps(review_steps(pull[0], again, s.get("gaps", ()), out.get("folder", "")), n, " " * len(mark))
    if not items:
        lines.append("")
        add("No item can start, and no PR waits for you. The start of this run says what you can do now.")
    heading("THEN RUN SHIPIT AGAIN" if yours else "RUN SHIPIT AGAIN", YELLOW)
    return "\n".join([*lines, f"  {again}"])
