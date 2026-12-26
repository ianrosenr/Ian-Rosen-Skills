"""Checks the IMPLEMENTME.md of this folder, for the planning session that wrote it. Run: python3 plan_check.py [--plan <path of plan.md>]

First it pastes the rule of each decision that the file names. Then it prints each problem, or `ok`.
--plan: the plan is in another repo.
"""

import argparse
import sys
from pathlib import Path

import decisions_md
from implementme_md import bad_touch, warnings


def problems(folder, plan):
    """Paste the rules, then return what is wrong."""
    path = folder / "IMPLEMENTME.md"
    if not path.exists():
        return ["there is no IMPLEMENTME.md in this folder"]
    missing = decisions_md.paste_file(path, plan)
    text = path.read_text()
    found = [f"{d} is not in force: look in docs/decisions.md for the row that replaced it" for d in missing] + warnings(text, folder)
    return found + ([bad] if (bad := bad_touch(text)) else [])


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", type=Path, default=Path("plan.md"))
    a = p.parse_args()
    found = problems(Path.cwd(), a.plan)
    print("\n".join(f"- {x}" for x in found) if found else "ok")
    if (path := Path("IMPLEMENTME.md")).exists():
        print(f"{sum(not x.startswith('  > ') for x in path.read_text().splitlines())} lines, the pasted rows not counted")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
