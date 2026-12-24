"""The end of a wave in the terminal: what it cost, one line for each item, and the next step for each state. Pure text."""

AGAIN = "Then run shipit again"
# state of an item -> what the owner does. An empty text: nothing to do, or the line of the item says it.
NEXT = {
    "PR": f"Review and merge it. You can merge the PRs in any order. {AGAIN}: it updates each other open PR and starts the next items. You have comments -> write them on the PR, then `/irs:shipit <PR#>`.",
    "PR open": f"Review and merge it. {AGAIN}.",
    "PR, no CI": f"The repo has no CI, so no test checks this change. Read the diff yourself, then merge. {AGAIN}.",
    "PR, CI failed": "Open the link of the failed check. Run it again (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. It fails again -> name the failure in a review comment on the PR, then `/irs:shipit <PR#>`.",
    "PR, CI not done": f"Wait for its checks on GitHub, then review and merge it. {AGAIN}.",
    "PR, conflict": "Open a Claude session in the main folder. Ask it to merge main into the branch that the line names. Read the result: no reviewer checks it.",
    "PR closed": "You closed the PR without a merge. The next run builds the item again from zero. You do not want the item -> remove it from plan.md.",
    "merged": "",
    "not checked": "The PR is merged, but plan.md does not show it. Check the item in plan.md with a small PR before the next run.",
    "planned": f"Merge the PR that the line names. {AGAIN}: it builds the item.",
    "held": f"Merge the PR that the line names. {AGAIN}.",
    "waiting": f"Merge a PR. {AGAIN}.",
    "needs you": f"Do the step of the line. {AGAIN}. A run that still goes builds the item by itself.",
    "approve plan": f"Read the file that the line names. {AGAIN}: it builds the item.",
    "not clean": "Do the step of the line.",
    "andon": "Do the step of the line.",
    "failing": "Do the step of the line.",
    "stopped": "Do the step of the line.",
    "failed": f"Do the step of the line. It gives none -> repair the cause. {AGAIN}: it continues.",
    "paused": "Look at the reason in the line. Then run shipit again: it continues.",
    "blocked": "Correct the `after:` mark that the line names with `/irs:architecture`.",
    "owner task": "Only you can do it. Do it, then check it in plan.md.",
    "no clone": f"Run the command in the line. {AGAIN}.",
    "merged in": "The PR of another item checks it in plan.md -> nothing to do. Else check it in plan.md with a small PR.",
    "plan PR": f"Repair the reason in the line, or review and merge the plan PR yourself. {AGAIN}.",
    "plan PR, checks run": f"shipit merges it when its checks pass. {AGAIN} after that.",
    "no plan PR": f"Run the command in the line. {AGAIN}: it merges the PR.",
    "old plan branch": "You need nothing from the branch -> run the command in the line. Else do nothing.",
    "plan merged": "",
    "docs PR": "Repair the reason in the line, or review and merge the PR yourself.",
    "docs merged": "",
}


def next_step(state):
    return NEXT["merged in" if state.startswith("merged in ") else state]


def render(out, again, chunk_reports=()):
    """The text for the owner. out: the summary of wave.run_wave. again: the command that starts shipit."""
    items = out["items"]
    usd = sum(session.get("usd") or 0 for s in items for session in s.get("sessions", {}).values())
    lines = ["", "The run ended.", f"cost of this run: ${usd:.2f}"]
    lines += [f"{s['item']}: {s['state']}: {s['detail']}" for s in items]
    lines += [f"chunk report: {path}" for path in chunk_reports]
    if not items:
        lines.append("No item can start, and no PR waits for you. The start of this run says what you can do now.")
    steps = {}
    for s in items:
        if text := next_step(s["state"]):
            steps.setdefault(text, []).append(s["item"])
    lines += ["", "Next:"] if steps else []
    lines += [f"- {', '.join(names)}: {text}" for text, names in steps.items()]
    return "\n".join([*lines, "", f"Run shipit again: {again}"])
