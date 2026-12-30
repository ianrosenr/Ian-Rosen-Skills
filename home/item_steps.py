"""The major steps of the build of an item, of a PR that agents correct, or of a conflict: for its page in the window. It only reads.

Each step is a fixed text. The facts come from the state files and the answer files of shipit, so no command, path or output gets to the page.
"""

from conflict_pr import CORRECTED, FAILED, MODE, QUESTION
from rounds import LAST
from run_record import ANDON, NOT_CLEAN, PAUSED, read_json

ASKS = "An agent has a question for you."
ENDS = {ANDON: ASKS, NOT_CLEAN: "The work is not done: the review is not clean.", "failing": "The work is not done: an agent could not finish it.",
        "failed": "The work is not done: a step failed.", "stopped": "The build did not start.", PAUSED: "The build stopped."}


def changed(path):
    try:
        return path.stat().st_mtime
    except OSError:
        return 0


def review_result(k, verdict):
    """The words for the verdict of review k, or "" when another step says it: a question, or the end of a build that is not clean."""
    if verdict == "clean":
        return f"Review {k}: no problem found."
    return f"Review {k}: problems found." if verdict == "findings" and k < LAST else ""


def security_result(verdict):
    return {"clean": "Security review: no problem found.", "findings": "Security review: problems found."}.get(verdict, "")


def checks_result(passed):
    return f"The checks of the repo {'passed' if passed else 'failed'}."


def github_result(checks):
    """checks: the line of state.json, for example `checks: pass`. "" when GitHub gave no result."""
    if checks == "checks: pass":
        return "The checks of GitHub passed."
    return "The checks of GitHub failed." if checks.startswith("checks: failed") else ""


def of_run(run_dir):
    """[(time, text)] of one run dir of shipit, in the order of their times."""
    state, out = read_json(run_dir / "state.json") or {}, []
    for label, agent in (state.get("agents") or {}).items():
        file, began = run_dir / f"{label}.json", agent.get("at", 0)
        answer = (read_json(file) or {}) if agent.get("done") else {}
        kind, _, number = label.partition("-")
        k = int(number) if number.isdigit() else 0
        if kind == "review" and k:
            out += [(began, f"Review {k} started."), (changed(file), review_result(k, answer.get("verdict")))]
        elif kind == "security":
            out.append((changed(file), security_result(answer.get("verdict"))))
        elif label == "impl-1" and answer.get("status") == "done":
            out.append((changed(file), "The code is written."))
        elif label == MODE:
            out.append((began, "An agent corrects the conflict."))
        elif label == "check-fix":  # MODE of checks_pr.py
            out.append((began, "An agent corrects the failed check."))
    out += [(x["at"], checks_result(x["passed"])) for x in (state.get("repo_checks") or {}).values()]
    end = (read_json(run_dir / "result.json") or {}).get("state")
    last = changed(run_dir / "result.json") or changed(run_dir / "state.json")
    if state.get("url"):
        out.append((state.get("pr_at") or last, "The PR is open."))
    out.append((state.get("checks_at") or last, github_result(state.get("checks", ""))))
    out.append((changed(run_dir / "result.json"), ENDS.get(end, "")))
    return sorted((x for x in out if x[1]), key=lambda x: x[0])


def listed(found):
    return [{"at": at, "text": text} for at, text in found]


def of_item(run_dir, plan, started, asks):
    """plan: IMPLEMENTME.md of the item. started: the time of its build, or 0. asks: the item waits for an answer of the owner."""
    found = of_run(run_dir)
    ready = started if (read_json(run_dir / "state.json") or {}).get("plan") else 0 if asks else changed(plan)
    if ready:
        found.insert(0, (ready, "The plan is ready."))
    if asks and ASKS not in [text for _, text in found]:
        found.append((changed(plan), ASKS))
    return listed(found)


def of_conflict(folder, number, since):
    """folder: `shipit/conflicts` or `shipit/checks` of the repo. since: the start of this correction, or 0: the last one."""
    runs = sorted((p for p in folder.glob(f"{number}-*") if p.is_dir() and changed(p) >= since), key=changed)
    found = of_run(runs[-1]) if runs else []
    file = folder / f"{number}.json"
    what = "failed check" if folder.name == "checks" else "conflict"
    end = {CORRECTED: f"The {what} is corrected.", QUESTION: ASKS, FAILED: f"The agent did not correct the {what}."}.get((read_json(file) or {}).get("state"))
    return listed(found + ([(changed(file), end)] if end else []))


def of_comments(folder, since):
    """folder: the run dir of the item. since: the start of this correction, or 0: the last one."""
    runs = sorted((p for p in folder.glob("comments-*") if (p / "state.json").exists() and changed(p / "state.json") >= since), key=lambda p: changed(p / "state.json"))
    return listed(of_run(runs[-1])) if runs else []
