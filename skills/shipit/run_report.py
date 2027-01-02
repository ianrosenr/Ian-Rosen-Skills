"""Writes the report of an item build and of a work chat (work_report.py), and what the owner sees in the terminal. Pure text: build.py gives the facts.

report-template.md has the format of the report. check_report.py in the private repo shipit-reports checks it.
"""

import test_value
from contracts import MODES
from run_record import ANDON, BUILT, FAILED, FAILING, NOT_CLEAN, OUTDATED, PAUSED, PR, STOPPED

RESULTS = {NOT_CLEAN: "not clean", ANDON: "andon", FAILING: "not clean", FAILED: "not clean"}
# Did the task name the case of a finding? Only these fixed words go in the report: a free text can hold a security finding.
SPEC = {"named": "the task named the case: ", "silent": "the task did not name the case: "}


def cell(text):
    return " ".join(str(text if text not in (None, "") else "none").split()).replace("|", "\\|")


def bullets(items):
    return "".join(f"\n  - {' '.join(str(i).split())}" for i in items)


def notes(answers):
    """(the notes of the implementer and the reviewer that the owner can see anywhere, the security notes). A security note never goes in the PR."""
    normal, security = [], []
    for data in answers:
        for n in data.get("notes") or []:
            (security if isinstance(n, dict) and n.get("security") else normal).append(str(n.get("text") if isinstance(n, dict) else n))
    return list(dict.fromkeys(normal)), list(dict.fromkeys(security))


def finding_rows(reviews, implementations, steps):
    """One row for each finding: where it came up, what fixed it, and why it was missed."""
    rows, fixed, missed, rulings = {}, {}, {}, {}
    for k, review in enumerate(reviews, 1):
        for f in review.get("findings") or []:
            rows.setdefault(f.get("id"), (k, f))
        missed |= {r.get("id"): SPEC.get(str(r.get("spec")), "") + str(r.get("miss_reason") or "none") for r in review.get("resolved") or [] if isinstance(r, dict)}
        rulings |= {d.get("id"): d.get("ruling") for d in review.get("disputes") or [] if isinstance(d, dict)}
    for label, data in implementations:
        fixed |= {i: steps.get(label, {}).get("after", "")[:7] for i in data.get("fixed") or [] if isinstance(i, str)}
    types = ("bug", "missing test", "security", "naming", "docs", "out of scope")
    return [f"| {cell(i)} | {k} | {f.get('type') if f.get('type') in types else 'bug (the reviewer gave no type)'} | {cell(f.get('problem'))} | "
            f"{fixed.get(i) or ('dispute ' + str(rulings[i]) if i in rulings else 'open')} | {cell(missed.get(i))} |" for i, (k, f) in rows.items()]


def report(r):
    """The text of report.md. r: the facts, see Build.facts() in build.py."""
    result = r["result"] or f"{RESULTS[r['state']]} ({cell(r['reason'])})"
    normal, security = notes([r["plan_notes"], *(d for _, d in r["answers"])])
    rows = finding_rows(r["reviews"], r["implementations"], r["steps"])
    andon = 1 if r["state"] == ANDON else 0
    steps = [f"{label}: {data.get('status') or data.get('verdict')}. Commit {r['steps'][label].get('after', '')[:7]}, file `{label}.json`." for label, data in r["answers"]]
    steps += [f"Result: {r['state']}{': ' + r['reason'] if r['reason'] else ''}."]
    sizes = "\n".join(f"| {part} | {files} | {added} | {removed} |" for part, (files, added, removed) in r["sizes"].items())
    versions = ", ".join(f"{mode} {MODES[mode]['version']}" for mode in dict.fromkeys([*r.get("chat_modes", []), *(s.get("mode") for s in r["steps"].values())]) if mode in MODES)
    no_price = sorted({s["no_price"] for s in r["sessions"] if s.get("no_price")})
    chosen = [f"{s['label']} ran on {s['provider']}: {s['why']}." for s in r["sessions"] if s.get("why")] + [f"{s['label']} stopped on {s['provider']}: it reached its usage limit." for s in r["sessions"] if "full" in s]
    sessions = "\n".join(f"| {s['label']} | {s.get('usd', 'not known')} | {s.get('calls', 'not known')} | {s.get('minutes', 'not known')} |" for s in r["sessions"])
    heading = r.get("heading") or f"# Shipit report: {r['repo'].split('/')[-1]} {r['item']} {r['title']}"
    plan = f", plan {r['implementme']}" if "implementme" in r else ""  # a work chat has no plan
    return f"""{heading}

## Facts
| fact | value |
|---|---|
| repo | {r['repo']} |
| item | {r['item']}: {cell(r['title'])} |
| item type | {r['type']} |
| mode | {r['mode']} |
| date | {r['ended'][:10]} |
| result | {result} |
| PR | {f"#{r['pr']}" if r['pr'] and r['state'] == PR else 'no PR'} |
| CI checks | {r['checks'].removeprefix('checks: ') if r['state'] == PR else 'no PR'} |
| plugin commit | {r['plugin'] or 'none'} |
| skill versions | {versions or 'not known'}{plan} |
| agent types | headless sessions of {' and '.join(r['providers']) or 'no provider'}, each with the contract of its mode in rules/contracts.json |
| learn mode | {'on' if r['learn'] else 'off'} |

## Task
{r['line']}
{r['goal']}

## Outcome
- Review rounds: {len(r['reviews'])}.{f"{chr(10)}- Review path: {r['review_path']}." if r.get('review_path') else ''}
- Andons (the implementer or reviewer stopped to ask): {andon}{bullets([r['reason']] if andon else [])}
- Owner steps (the owner had to act during the run): 0
- Found outside this task (`notes` of the planner, the implementer and the reviewer): {len(normal) + len(security)}{bullets(normal + [f'security: {n}' for n in security])}

### Value of the tests
{test_value.item_text([d for _, d in r['implementations']], r['reviews'])}

## Steps
{chr(10).join(f'{k}. {s}' for k, s in enumerate(steps, 1))}

## Change size
| part | files | lines added | lines removed |
|---|---|---|---|
{sizes}

## Review findings
{chr(10).join(['| id | round | type | finding (one line) | fix (commit) | miss_reason |', '|---|---|---|---|---|---|', *rows]) if rows else 'none'}

## Deviations from the skill
{chr(10).join(f'- {e}' for e in r['events']) or 'none'}

{r.get('extra', '')}## Cost
| agent | usd | calls | minutes |
|---|---|---|---|
{sessions or '| none | 0 | 0 | 0 |'}
{f"The cost is not complete: rules/providers.json has no price for {', '.join(no_price)}.{chr(10)}" if no_price else ''}{''.join(f"{c}{chr(10)}" for c in chosen)}
{r['cost']}

Fluff judgement: not judged by the run. The daily report review reads the "Fluff candidates" table.

## Time
- Run: {r['started']} to {r['ended']}, {r['minutes']} min.

## Skill changes suggested
{'none: a script wrote this report. The daily report review looks for the cause of each finding and of each line under Deviations.' if rows or r['events'] else 'none'}

## Next
{r.get('next') or next_step(r)}
"""


def next_step(r):
    """What the owner does after this end."""
    folder, item = r["folder"], r["item"]
    if r["state"] == PR:
        if r["checks"].startswith("checks: failed"):
            return (f"Open the link of the failed check. Run it again (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. "
                    f"It fails again -> name the failure in a review comment on the PR, then `/irs:shipit {r['pr']}`.")
        if r["checks"].startswith("checks: not started"):
            return f"Merge main into the branch of PR #{r['pr']} and push it: GitHub starts no checks before that. shipit home does this by itself. Then review the PR on GitHub."
        first = "No test checks this change: read the diff yourself before you merge. " if r["checks"].startswith("checks: none") else ""
        return f"{first}Review PR #{r['pr']} on GitHub. You have comments -> `/irs:shipit {r['pr']}`. You merged it -> `/irs:shipit` for the next items."
    return {
        NOT_CLEAN: f"The branch and the folder stay. Ask your coding agent in {folder} to fix the open findings and to open the PR. Then read the diff yourself: no reviewer checked that fix. Optional: `/irs:retro {item}`.",
        ANDON: f"Answer the question: `/irs:implementme {item}` in {folder}. Then `/irs:shipit` there." if r["mode"].startswith("build") else f"Answer the question in a comment on the PR. Then `/irs:shipit {r['pr']}` again.",
        FAILING: f"Read the reason. The plan is wrong -> correct it with `/irs:implementme {item}` in {folder}, then `/irs:shipit` there: it builds the item again.",
        FAILED: "Repair the cause that the reason names. Then `/irs:shipit` again: it continues at the step that failed.",
        BUILT: "Review and merge the PR that it is built on. Then `/irs:shipit` opens the PR of this item.",
        OUTDATED: "Nothing: `/irs:shipit` plans and builds the item again.",
        PAUSED: "`/irs:shipit` again: it continues at the next step.",
        STOPPED: "Do what the reason says. Then `/irs:shipit` again.",
    }[r["state"]]


def terminal(r):
    """The result for the owner, in the terminal."""
    out = [f"{r['item']}: {r['result'] or r['state']}{': ' + r['reason'] if r['reason'] else ''}"]
    normal, security = notes([d for _, d in r["answers"]])
    out += [f"- built: {' '.join(str(d['summary']).split())}" for _, d in reversed(r["implementations"]) if d.get("summary")][:1]
    for k, review in enumerate(r["reviews"], 1):
        out += [f"- review {k}: {review['verdict']}"] + [f"    {f.get('id')} {f.get('where', '')}: {' '.join(str(f.get('problem')).split())}" for f in review.get("findings") or []]
    out += [f"- comment {c.get('id')}: {c.get('action')}" for c in r["comments"]]
    out += [f"- found outside this task: {n}" for n in normal]
    out += [f"- SECURITY, found outside this task (it is not in the PR): {n}" for n in security]
    out += [f"- note: {e}" for e in r["events"]]
    if r["state"] == PR:
        out.append(f"- PR: {r['url']} ({r['checks']})")
    out += [f"- old work: git branch {b}" for b in r["old_branches"]]
    unknown = sum("usd" not in s for s in r["sessions"])
    out.append(f"- cost: ${sum(s.get('usd') or 0 for s in r['sessions']):.2f}{f' (and {unknown} sessions with a cost that is not known)' if unknown else ''}. Report: {r['report']}")
    return "\n".join([*out, f"Next: {next_step(r)}"])
