"""Shows the record of the test runs for each repo. Run: python3 report.py [days]"""

import sys
import time
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testing import store  # noqa: E402


def repeats(runs):
    """The runs that did the work of an earlier pass again: the same key, and no file changed in one of them."""
    seen, out = set(), []
    for r in runs:
        if r["key"] and not r["changed"] and r["exit"] == 0:
            if r["key"] in seen:
                out.append(r)
            seen.add(r["key"])
    return out


def text(runs):
    lines = ["| repo | runs | minutes | CPU minutes | failed | not finished | repeat a pass | minutes of these |", "|---|---|---|---|---|---|---|---|"]
    for repo in sorted({r["repo"] for r in runs}):
        own = [r for r in runs if r["repo"] == repo]
        again = repeats(own)
        lines.append(f"| {repo} | {len(own)} | {sum(r['seconds'] for r in own) / 60:.1f} | {sum(r['cpu'] for r in own) / 60:.1f} | {sum(bool(r['exit']) for r in own)} "
                     f"| {sum(r['exit'] is None for r in own)} | {len(again)} | {sum(r['seconds'] for r in again) / 60:.1f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    days = float(sys.argv[1]) if len(sys.argv) > 1 else 7
    print(text([r for r in store.runs() if r["at"] > time.time() - days * 86400]))
