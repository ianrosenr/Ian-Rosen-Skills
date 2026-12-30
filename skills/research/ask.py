"""Asks the research agent one question, in its own session. A talk with the owner (grill, architecture, ready, the open questions of an item) runs it, so the talk needs no web tools and no research rules.

    python3 ask.py --by grill --file docs/research/2026-12-24-queues.md <<'Q'
    Question: ...
    Context: ...
    Decisions that limit the answer: ...
    Q

The agent (mode research-agent in rules/contracts.json) writes the findings in --file. This command prints its short answer.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shipit"))
from run_record import read_json
from sessions import headless
from shell import common_dir, run


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--by", required=True, choices=["grill", "architecture", "ready", "implementme"])
    p.add_argument("--file", required=True, type=Path)
    a = p.parse_args()
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    file = (top / a.file).resolve()
    if a.by == "implementme":  # the session of the open questions of an item: the file stays out of the repo folder
        items = (common_dir(top) / "shipit").resolve()
        if file.parent.parent != items or not file.parent.name.startswith("T-") or file.suffix != ".md":
            sys.exit("--file must be research-<slug>.md in the folder of the notes file")
    elif file.parent != (top / "docs" / "research").resolve() or file.suffix != ".md":
        sys.exit("--file must be docs/research/<date>-<slug>.md")
    if file.exists():
        sys.exit(f"{a.file} exists. Read it, or take another name")
    file.parent.mkdir(parents=True, exist_ok=True)
    log = common_dir(top) / "shipit" / "research" / f"{file.stem}.json"
    ok, said, _ = headless(top, "research-agent", f"{sys.stdin.read().strip()}\nCalled by: /irs:{a.by}\nFile: {file}\n", log)
    print((read_json(log) or {}).get("result") or said)
    if not ok or not file.exists():
        sys.exit(f"the research did not end well: {said or 'no findings file'}. Log: {log}")


if __name__ == "__main__":
    main()
