"""Writes the report of a finished chunk from the records of its items. chunk-report-template.md has the format.

The daily report review compares these reports to tune the size of a chunk. It also makes the two judgments that a script cannot make.
"""

import json
import re
import time

import test_value
from failure_report import fact, save_report
from plan_md import parse_plan
from run_record import read_json
from shell import common_dir, run

UNKNOWN = "not recorded"
NOT_JUDGED = "not judged by the run: the daily report review decides"
MAX_LINES = 400  # src and tests lines of an item that is easy to review


def number(text):
    return float(text.replace(",", "")) if re.fullmatch(r"[\d,]+(\.\d+)?", text.strip()) else None


def part(report, heading):
    return report.split(f"\n## {heading}\n", 1)[-1].split("\n## ", 1)[0] if f"\n## {heading}\n" in report else ""


def rows(text, first):
    """The cells of each table row that starts with one of these words."""
    cells = ([c.strip() for c in re.split(r"(?<!\\)\|", x)[1:-1]] for x in text.splitlines() if x.startswith("|"))
    return [c for c in cells if c and c[0].startswith(first)]


def item_facts(run_dir):
    """The numbers of one item. None: its record does not have it."""
    path = run_dir / "report.md"
    report = path.read_text() if path.exists() else ""
    result = read_json(run_dir / "result.json") or {}
    sizes = [number(c) for r in rows(part(report, "Change size"), ("src", "tests")) for c in r[2:4]]
    total = next((r for r in rows(part(report, "Cost"), "total") if len(r) >= 9), [])  # the first table of cost.py
    rounds = re.search(r"(?m)^- Review rounds: (\d+)", report)
    findings = part(report, "Review findings")
    pr = result.get("pr") or fact(report, "PR").split(" ")[0].lstrip("#")
    costs = [(read_json(run_dir / f"{name}.json") or {}).get("total_cost_usd") for name in ("wave-implementme", "wave-shipit")]  # wave-shipit: a build of shipit 1
    if result.get("usd") is not None:
        costs[1] = result["usd"]
    return {
        "pr": pr if str(pr).isdigit() else None,
        "lines": sum(sizes) if sizes and None not in sizes else None,
        "rounds": int(rounds.group(1)) if rounds else None,
        "findings": len(rows(findings, tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))) if findings else None,  # the head of the table starts with a small letter
        "cache": number(total[7]) if total else None,
        "minutes": number(total[8]) if total else None,
        "usd": round(sum(c for c in costs if c is not None), 2) if any(c is not None for c in costs) else None,
    }


def show(value):
    return UNKNOWN if value is None else f"{value:,.2f}".rstrip("0").rstrip(".")


def text(repo, n, name, items, owner_tasks, plan, decisions, dates, tests):
    """items: {item id: item_facts}. plan, decisions and dates: values of the Facts table. tests: the table of test_value.py."""
    columns = ("lines", "rounds", "findings", "cache", "minutes", "usd")
    table = [f"| {tid} | {'#' + f['pr'] if f['pr'] else UNKNOWN} | " + " | ".join(show(f[c]) for c in columns) + " |" for tid, f in items.items()]
    totals = [[f[c] for f in items.values() if f[c] is not None] for c in columns]
    sizes = {tid: f["lines"] for tid, f in items.items() if f["lines"] is not None}
    largest = max(sizes, key=sizes.get, default=None)
    return f"""# Chunk report: {repo.split('/')[-1]} chunk {n} {name}

## Facts
| fact | value |
|---|---|
| repo | {repo} |
| chunk | {n}: {name.replace('|', '/')} |
| items | {len(items)}; owner tasks: {owner_tasks} |
| plan | {plan} |
| decisions | {decisions} |
| plan commit to last item PR | {dates} |

## Items
| item | PR | src+tests lines | review rounds | findings | cache read | agent minutes | headless sessions $ (implementme + shipit) |
|---|---|---|---|---|---|---|---|
{chr(10).join(table)}
| total | | {' | '.join(show(sum(t)) if t else UNKNOWN for t in totals)} |

### Value of the tests
{tests}

## Size check
- Items per chunk: {len(items)}. In 2-10: {'yes' if 2 <= len(items) <= 10 else 'no'}.
- Largest item: {f"{largest}, {show(sizes[largest])} lines. Under {MAX_LINES}: {'yes' if sizes[largest] < MAX_LINES else 'no'}." if largest else UNKNOWN + '.'}
- Items that finished one feature together (merge candidates): {NOT_JUDGED}.
- Plan PR size: {plan}. The owner's review time: {UNKNOWN}.

## Lessons for chunk size
{NOT_JUDGED}.
"""


def write(top, repo, n):
    """Write the report of chunk n and save it. Return where it is. repo: owner/name of the app."""
    common, name = common_dir(top), repo.split("/")[-1]
    plan_md = run("git", "show", "origin/main:plan.md", cwd=top)
    chunk = next(c for c in parse_plan(plan_md) if c["n"] == n)
    title = re.search(rf"(?m)^### Chunk {n}: (.*?) \| status:", plan_md).group(1)
    items, folders, fails, bugs = {}, {}, [], []
    for i in chunk["items"]:
        if not i["owner"]:
            other = i["repo"] and i["repo"].split("/")[-1]
            folders[i["id"]] = top if not other or other == name else top.parent / other
            run_dir = (common_dir(folders[i["id"]]) if folders[i["id"]].is_dir() else common) / "shipit" / i["id"]
            items[i["id"]] = item_facts(run_dir)
            more = test_value.of_run(run_dir)
            fails, bugs = fails + more[0], bugs + more[1]
    fields = "number,createdAt,mergedAt,files"
    found = json.loads(run("gh", "pr", "list", "--state", "merged", "--head", f"plan-chunk-{n}", "--json", fields, cwd=top) or "[]")
    pr = found[0] if found else None
    plan, start = UNKNOWN, UNKNOWN
    if pr:
        day = lambda t: time.mktime(time.strptime(t, "%Y-%m-%dT%H:%M:%SZ"))  # noqa: E731
        plan = f"plan PR #{pr['number']}: {len(pr['files'])} plan files, {sum(f['additions'] for f in pr['files'])} lines added; open {(day(pr['mergedAt']) - day(pr['createdAt'])) / 3600:.1f} h from created to merged"
        start = pr["mergedAt"][:10]
    merged = [run("gh", "pr", "view", f["pr"], "--json", "mergedAt", "-q", ".mergedAt", cwd=folders[tid], check=False)[:10] for tid, f in items.items() if f["pr"] and folders[tid].is_dir()]
    decided = run("git", "grep", "-lE", rf"^- chunk: {n}([^0-9]|$)", "origin/main", "--", "docs/adr/", cwd=top, check=False).splitlines()  # each decision has one ADR
    report = text(repo, n, title, items, len(chunk["items"]) - len(items), plan, str(len(decided)),
                  f"{start} to {max(filter(None, merged), default=UNKNOWN)}", test_value.table(fails, bugs, test_value.suite(top)))
    path = common / "shipit" / f"chunk-{n}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(report)
    return save_report(path, f"{time.strftime('%Y-%m-%d')}-{name}-chunk-{n}")
