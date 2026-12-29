"""The one line that says what a build does now, and for how many minutes: for the row of its chat, and for the end of the chat.

The step comes from steps.log, and only its known forms count, so no other text of a build gets into the line.
"""

import re

AGENT = re.compile(r"((?:impl|review|security)-\d+)b?: (.+)")
CHECKS = re.compile(r"PR \d+: waiting for its checks")
GITHUB = "Waits for the checks of GitHub"
STARTS = "The build starts"


def step(lines, words):
    """The name of the step that runs now, or None when no line says one. words: builds.words().
    Two agents can work at the same time: the security review shows only when it is the one that is left."""
    running, last = {}, None
    for line in lines:
        if CHECKS.fullmatch(line):
            running, last = {"checks": GITHUB}, GITHUB
        elif m := AGENT.fullmatch(line):
            label, said = m[1], m[2]
            name = words(f"{label}: ").partition(":")[0]
            if said.startswith(("the checks", "it ran on ")):  # a result, or the provider of a session: the step stays
                continue
            running.pop(label, None)
            if said.startswith("first the checks"):
                running[label] = last = f"{name}: checks of the repo"
            elif said == "started":
                running[label] = last = name
    security = [n for label, n in running.items() if label.startswith("security")]
    return next((n for label, n in reversed(running.items()) if not label.startswith("security")), security[0] if security else last)


def update(build, lines, at, words, waits, now):
    """The record of the build with its line. at: when the last line of steps.log came. waits: what build_wait.of() says."""
    name, before = step(lines, words) or STARTS, build.get("name")
    began = build.get("began", now) if name == before else at if lines else now
    since = build.get("since", now) if waits == build.get("wait") else now
    minutes = int(max(0, now - (since if waits else began)) // 60)
    return {**build, "name": name, "began": began, "wait": waits, "since": since, "line": f"{waits or name}, {minutes} min"}
