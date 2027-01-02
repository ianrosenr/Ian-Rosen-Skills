"""The report of a build of a work chat: the lines that the chat adds, and the report that goes to the daily review.

It has the form of the report of an item (run_report.py). It never has the text of a security finding or of a security note.
Of a security finding it shows only the class, as a CWE number: the daily review counts which class repeats.
The run dir keeps the lines in NOTES, and in RECORD the facts of the last saved report, so a later line can save that report again.
"""

import datetime
import re
import threading

import run_report
import test_value
import usage_stop
import work_md
from failure_report import save_report
from run_record import ANDON, BUILT, FAILED, FAILING, NOT_CLEAN, PAUSED, PR, STOPPED, read_json, write_json
from security_review import LABEL as SECURITY

NOTES, RECORD, CHAT_MODE = "chat-notes.txt", "work-report.json", "home-work"
HIDDEN = "text not in the report"
CLASS = re.compile(r"\bCWE-\d{1,5}\b")  # only this fixed form goes in the report: another text of an agent can describe the hole
LATE = "work chat (notes added after the build)"
LOCK = threading.Lock()  # two late lines at the same time: the app saves them in two threads


def note(folder, text):
    """Add the lines of the chat. folder: its run dir."""
    lines = [x for line in text.splitlines() if (x := re.sub(r"^\s*-(\s+|$)", "", line).strip())]
    if not lines:
        raise ValueError("The note has no line")
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / NOTES).open("a") as f:
        f.write("".join(f"{x}\n" for x in lines))


def lines_of(folder):
    path = folder / NOTES
    return path.read_text().splitlines() if path.exists() else []


def opened(folder):
    """A build starts: a new line is for its report, so it does not save the report of an earlier build again."""
    if record := read_json(folder / RECORD):
        write_json(folder / RECORD, {**record, "open": True})


def save(build, end):
    """Save the report of this end of a build of work.py. Say where it is, or None: this end has no report."""
    if not build.state or not build.state.get("sessions"):  # no agent started, also not for an earlier try of this build
        if build.state and (record := read_json(build.place / RECORD)):  # opened() marked it, and this build has no report
            write_json(build.place / RECORD, {**record, "open": False})
        return None
    if end.state in (PAUSED, BUILT, STOPPED) or (end.state == FAILED and usage_stop.again(str(end.reason))):
        return None  # a later run of this build saves it
    record = read_json(build.place / RECORD) or {}
    if "first_note" not in build.state:  # the lines of the reports of earlier builds do not show again
        build.state.save(first_note=record.get("upto", 0))
    return write(build.place, facts(build, end), build.state["first_note"], lines_of(build.place))


def again(folder):
    """Save the last report again when the chat added a line after it, and no build is in the middle."""
    with LOCK:
        record, lines = read_json(folder / RECORD), lines_of(folder)
        if not record or record["open"] or len(lines) <= record["upto"]:
            return
        write(folder, {**record["facts"], "mode": LATE}, record["first"], lines)


def write(folder, data, first, lines):
    path = folder / "report.md"
    shown = "".join(f"- {x}\n" for x in lines[first:]) or "none\n"
    path.write_text(run_report.report({**data, "extra": f"## Notes of the chat\n{shown}\n"}))
    write_json(folder / RECORD, {"facts": data, "first": first, "upto": len(lines), "open": False})
    return save_report(path, f"{data['ended'][:10]}-{data['repo'].split('/')[-1]}-{data['item']}")


# ------------------------------------------------------------ the facts


def facts(build, end):
    """The facts of an item report, with the values of a work chat and with no security text."""
    data = build.facts(end, datetime.datetime.now(datetime.timezone.utc))
    spec = build.spec_file.read_text()
    number = re.search(r"\d+$", build.wt.name)
    reviews = data["reviews"]
    secret = {str(f.get("id")) for r in [*reviews, read_json(build.run_dir / f"{SECURITY}.json") or {}] for f in r.get("findings") or []
              if f.get("type") == "security" or str(f.get("id")).startswith("S-")}
    count, plain = 0, 0
    answers = []
    for label, answer in data["answers"]:
        notes = []
        for n in answer.get("notes") or []:
            if isinstance(n, dict) and n.get("security"):
                count += 1
                n = {"text": f"security note {count} ({HIDDEN})", "security": True}
            elif secret:  # an agent can write about a finding in a plain note, for example its security pick
                plain += 1
                n = f"note {plain} ({HIDDEN})"
            notes.append(n)
        answers.append((label, {**answer, "notes": notes}))
    hidden = bool(secret or count)
    reason = safe_reason(end, hidden, secret)
    cost = build.cost()
    data |= {
        "item": f"work-{number[0] if number else build.wt.name}", "repo": build.repo or build.common.parent.name, "title": work_md.title(spec), "line": work_md.title(spec),
        "goal": work_md.section(spec, "Goal"), "mode": "work chat", "reason": reason, "result": f"failed ({run_report.cell(reason)})" if end.state == FAILED else data["result"],
        "checks": data["checks"] or ("not waited for" if data["pr"] else "no PR"), "sessions": [{k: v for k, v in s.items() if v is not None} for s in data["sessions"]], "answers": answers, "comments": [],
        "implementations": [(x, {"fixed": d.get("fixed"), "test_failures": safe_failures(d, hidden)}) for x, d in data["implementations"]], "reviews": [safe_review(r, secret) for r in reviews],
        "events": [e.split(":")[0] if e.startswith("the security review did not run") else e for e in data["events"]],
        "cost": cut_steps(cost) if hidden else cost, "sizes": build.sizes(), "type": build.item_type(), "chat_modes": [CHAT_MODE],
    }
    data["heading"] = f"# Work report: {data['repo'].split('/')[-1]} {data['item']} {data['title']}"
    data["next"] = next_step(data)
    if path := build.state.get("path"):
        data["review_path"] = f"{path['path']}: {path['reason']}"
    return data


def safe_reason(end, hidden, secret):
    """The reason of the end. An agent can write a finding in its own words, so such a text goes out."""
    reason = str(end.reason or "")
    if reason.startswith("the security review did not run"):
        return reason.split(":")[0]
    if m := re.match(r"(review-\d\+? gave no result)", reason):  # the rest is the reply of the reviewer
        return m[1]
    if hidden and end.state in (ANDON, FAILING, FAILED):
        return f"{HIDDEN}: this build has a security finding or note"
    if findings := end.more.get("findings"):
        reason += ": " + " | ".join(f"{i}: security finding ({HIDDEN})" if (i := f.split(":")[0]) in secret else f for f in findings)
    return reason


def safe_failures(answer, hidden):
    """The test failures. A name or a cause can tell a security finding, so then only the kind and the value stay."""
    found = test_value.failures([answer])
    return [{"test": f"{f['kind']} test ({HIDDEN})", "value": f["value"]} for f in found] if hidden else found


def safe_review(review, secret):
    """The review with no text of a security finding."""
    out = dict(review)
    out["findings"] = [{"id": f.get("id"), "type": "security", "problem": f"security finding ({HIDDEN}), class: {kind(f)}"} if str(f.get("id")) in secret else f for f in review.get("findings") or []]
    for key, text in (("resolved", "miss_reason"), ("disputes", "ruling")):
        out[key] = [{**x, text: "not shown"} if isinstance(x, dict) and str(x.get("id")) in secret else x for x in review.get(key) or []]
    return out


def kind(finding):
    """The class of a security finding: its CWE number, or `not known`."""
    found = CLASS.search(str(finding.get("rule")))
    return found[0] if found else "not known"


def cut_steps(cost):
    """The token tables with only the name of the tool in each step: a command can hold the text of a finding."""
    return re.sub(r"(?m)^(\| [\w+-]+ \| )`([\w-]+).*`( \| [\d,]+ \| [\d,]+ \| [\w ]+ \|)$", r"\1`\2`\3", cost)


def next_step(data):
    """What the owner does after this end. An item report names commands that a work chat does not use."""
    if data["state"] == PR:
        first = f"Review PR #{data['pr']} on GitHub." if data["pr"] else "Read the diff of the branch."
        return f"{first} You want a change -> write it in the work chat."
    return {
        ANDON: "Answer the question in the work chat. It then starts a build again.",
        NOT_CLEAN: "Read the reason in the work chat. It starts a build again only after your yes.",
        FAILING: "Read the reason in the work chat. It starts a build again only after your yes.",
        FAILED: "The work chat continues the build one time. It fails again -> read the reason in the chat.",
    }[data["state"]]
