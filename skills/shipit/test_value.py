"""Shows how useful each kind of test is. Run in the repo of an app: python3 test_value.py

It counts the test failures that the implementers explained (`test_failures`), and the bugs that no test showed (`would_catch` of a review).
The path of a test gives its kind: `integration`, `e2e`, or none of them for a unit test (rules/parts/test-mix.md).
"""

import re
from pathlib import Path

from run_record import read_json
from shell import common_dir, run

KINDS = ("unit", "integration", "end-to-end")
COMPARED = ("unit", "integration")
VALUES = ("real bug", "old test", "test fault", "flaky")
OTHER = "no value given"
ENOUGH = 10  # failures of each kind, before a comparison means something
A_TEST = r"^[[:space:]]*((async )?def test_|(test|it)(\.[a-z]+)*\()"  # git on macOS does not know \s


def kind(test):
    path = str(test).split("::")[0].lower()
    return "end-to-end" if "e2e" in path else "integration" if "integration" in path else "unit"


def failures(answers):
    """The failures in the answers of the implementers."""
    found = [f for d in answers for f in d.get("test_failures") or [] if isinstance(f, dict) and f.get("test")]
    return [{**f, "kind": kind(f["test"]), "value": f.get("value") if f.get("value") in VALUES else OTHER} for f in found]


def missed(reviews):
    """The bugs that a review found and no test showed. A bug that stays open for two rounds counts one time."""
    bugs = {f.get("id"): f for d in reviews for f in d.get("findings") or [] if isinstance(f, dict) and f.get("type") == "bug" and f.get("would_catch") in (*KINDS, "none")}
    return list(bugs.values())


def of_run(run_dir):
    """(failures, missed bugs) of one item, with its comment runs."""
    fails, bugs = [], []
    for folder in (run_dir, *sorted(run_dir.glob("comments-*"))):
        fails += failures(d for p in sorted(folder.glob("impl-*.json")) if isinstance(d := read_json(p), dict))
        bugs += missed(d for p in sorted(folder.glob("review-*.json")) if isinstance(d := read_json(p), dict))
    return fails, bugs


def suite(top, ref="origin/main"):
    """{kind: the number of tests in the repo}. A test with a table of cases counts one time."""
    out = dict.fromkeys(KINDS, 0)
    for line in run("git", "grep", "-cE", A_TEST, ref, "--", "*test*.py", "*.test.*", "*.spec.*", cwd=top, check=False).splitlines():
        path, count = line.removeprefix(f"{ref}:").rsplit(":", 1)
        out[kind(path)] += int(count)
    return out


def reading(fails, bugs):
    """What the numbers say, in one or two lines."""
    count = {k: sum(f["kind"] == k for f in fails) for k in COMPARED}
    share = {k: sum(f["kind"] == k and f["value"] == "real bug" for f in fails) / count[k] if count[k] else 0 for k in COMPARED}
    if min(count.values()) < ENOUGH:
        out = [f"- Too few failures to compare: {count['unit']} unit and {count['integration']} integration. Each kind needs {ENOUGH}."]
    else:
        out = [f"- A failure was a real bug: unit {share['unit']:.0%}, integration {share['integration']:.0%}. The kind with the higher share gives more for each failure."]
    if bugs:
        out.append(f"- Bugs that no test showed: {len(bugs)}. {sum(b['would_catch'] == 'integration' for b in bugs)} of them needed an integration test.")
    return out


def table(fails, bugs, tests):
    """The comparison of the two kinds, as text for a report."""
    rows = [f"| {k} | {tests[k]} | " + " | ".join(str(sum(f["kind"] == k and f["value"] == v for f in fails)) for v in (*VALUES, OTHER)) + f" | {sum(b['would_catch'] == k for b in bugs)} |" for k in KINDS]
    head = f"| kind | tests now | {' | '.join(VALUES)} | {OTHER} | missed bugs that this kind would show |"
    return "\n".join([head, "|---" * (len(VALUES) + 4) + "|", *rows, "", *reading(fails, bugs)])


def item_text(implementations, reviews):
    """The part of an item report."""
    fails, bugs = failures(implementations), missed(reviews)
    lines = [f"- {f['kind']} | {f['value']} | `{f['test']}`" + (f" | {' '.join(str(f['why']).split())}" if f.get("why") else "") for f in fails]
    lines += [f"- missed bug {b.get('id')} | would show it: {b['would_catch']}" for b in bugs]
    return "\n".join(lines) or "none"


def main():
    top = Path(run("git", "rev-parse", "--show-toplevel").strip())
    found = [of_run(d) for d in sorted((common_dir(top) / "shipit").glob("T-*")) if d.is_dir()]
    print(table([f for fails, _ in found for f in fails], [b for _, bugs in found for b in bugs], suite(top)))


if __name__ == "__main__":
    main()
